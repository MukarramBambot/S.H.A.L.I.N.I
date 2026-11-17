"""Measure a real Windows text window using a disposable project and native controls."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep


def run(args, root):
    warmup = None
    if args.warm_runtime:
        before = monotonic()
        import tensorflow as tf

        tf.constant(0)
        warmup = monotonic() - before
    started = monotonic()
    import psutil
    import config
    from brain.knowledge.sqlite_store import BrainSQLiteStore
    from brain.inference.shalini_t1_backend import T1Backend

    db = root / "gui.db"
    BrainSQLiteStore.__init__.__defaults__ = (str(db),)
    config.BRAIN_CORE_ENABLED = True
    config.BRAIN_CORE_BACKEND = "t1"
    config.BRAIN_CORE_PROJECT_ID = "phase07_gui"
    config.BRAIN_CORE_T1_CHECKPOINT = str(Path(args.t1).resolve())
    times = {}
    stages = {name: Event() for name in ("loading", "generating")}
    models = []

    def stamp(name):
        times.setdefault(name, monotonic() - started)
        if name == "interactive":
            idle.setdefault("working_set_bytes", psutil.Process().memory_info().rss)

    idle = {}
    load, generate = T1Backend.load, T1Backend.generate

    def measured_load(self, *a, **kw):
        models.append(self)
        stamp("loading")
        stages["loading"].set()
        result = load(self, *a, **kw)
        stamp("model_ready")
        return result

    def measured_generate(self, *a, **kw):
        stamp("generating")
        stages["generating"].set()
        return generate(self, *a, **kw)

    T1Backend.load = measured_load
    T1Backend.generate = measured_generate
    prompts = (["6 * 7", "Continue the sequence abcd"] if args.action == "complete" else
               ["Continue the sequence " + "abcd" * 120])
    checks = ["42", "Backend: SHALINI-T1"]
    cancellation = args.action.removeprefix("cancel-")
    errors = []

    if args.launcher == "shalini_overlay":
        import shalini_overlay as overlay

        initialize = overlay.Overlay.__init__

        def attach(surface, window):
            initialize(surface, window)
            stamp("window_created")
            ordinal = 0

            def enter():
                surface.act_ask()
                surface.entry.insert(0, prompts[ordinal])
                stamp("interactive")
                surface._submit()

            def tick():
                nonlocal ordinal
                if cancellation in stages and stages[cancellation].is_set():
                    stamp("cancel_requested")
                    surface.act_quit()
                    return
                canvas = surface.c
                if args.action == "complete" and any(
                    canvas.type(item) == "text" and checks[ordinal] in canvas.itemcget(item, "text")
                    for item in canvas.find_withtag("bubble")
                ):
                    stamp("deterministic_reply" if ordinal == 0 else "first_model_reply")
                    ordinal += 1
                    if ordinal == len(prompts):
                        surface.act_quit()
                        return
                    window.after(150, enter)
                window.after(20, tick)

            window.after(280, enter)
            window.after(350, tick)
            window.after(115000, surface.act_quit)
        overlay.Overlay.__init__ = attach
    else:
        import webview

        make = webview.create_window

        def attach(*a, **kw):
            window = make(*a, **kw)
            stamp("window_created")
            dashboard = args.launcher == "shalini_dashboard"
            field = "#ask" if dashboard else "#input"
            action = "document.querySelector('#asksend').click()" if dashboard else (
                "document.querySelector('#composer').requestSubmit()")
            feed = "document.querySelector('#feedmsg').textContent" if dashboard else (
                "document.querySelector('#log .shalini:last-child .body')?.textContent")

            def exercise():
                try:
                    for index, prompt in enumerate(prompts):
                        stamp("interactive")
                        window.evaluate_js(
                            f"document.querySelector('{field}').value={json.dumps(prompt)}; {action}")
                        until = monotonic() + 110
                        while monotonic() < until:
                            value = window.evaluate_js(feed)
                            if cancellation in stages and stages[cancellation].is_set():
                                stamp("cancel_requested")
                                return
                            if args.action == "complete" and value and checks[index] in value:
                                stamp("deterministic_reply" if index == 0 else "first_model_reply")
                                break
                            sleep(.02)
                        else:
                            raise TimeoutError(f"GUI did not show the expected stage. Last reply: {value!r}")
                except Exception as exc:
                    errors.append(str(exc))
                finally:
                    if dashboard:
                        window.evaluate_js("document.querySelector('[data-act=quit]').click();")
                    else:
                        window.destroy()
            window.events.loaded += exercise
            return window
        webview.create_window = attach

    if args.launcher == "shalini_overlay":
        overlay.main()
    else:
        runpy.run_module(args.launcher, run_name="__main__")
    from brain.application import close_application
    close_application()
    stamp("window_closed")
    if args.action == "complete":
        if "first_model_reply" not in times:
            raise AssertionError((errors, times))
    else:
        deadline = monotonic() + 70
        states = []
        while monotonic() < deadline:
            if db.exists():
                with closing(sqlite3.connect(db)) as sql:
                    states = sql.execute("SELECT step_name, state_snapshot FROM checkpoints "
                                         "WHERE step_name IN ('RESPOND','STOP')").fetchall()
                if any(stage == "STOP" and json.loads(state)["status"] == "CANCELLED" for stage, state in states) and all(
                    not model.health()["loaded"] for model in models
                ):
                    stamp("task_cancelled_and_unloaded")
                    break
            sleep(.05)
        if "cancel_requested" not in times or "task_cancelled_and_unloaded" not in times:
            raise AssertionError((errors, times, states))
    return {"launcher": args.launcher, "action": args.action, "seconds_from_start": times,
            "streaming_ui": False, "runtime_warmup_seconds": warmup, "interactive_resources": idle}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t1", required=True)
    parser.add_argument("--launcher", choices=("shalini_dashboard", "shalini_hud", "shalini_overlay"), required=True)
    parser.add_argument("--action", choices=("complete", "cancel-loading", "cancel-generating"), default="complete")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--warm-runtime", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        result = run(args, Path(directory))
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
