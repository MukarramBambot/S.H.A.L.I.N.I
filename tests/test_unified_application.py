import asyncio
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from types import SimpleNamespace
import unittest
import wave
from unittest.mock import AsyncMock, Mock, patch

import config
from brain.application import CoreHost, UnifiedSession, application_session
from brain.core import ShaliniBrainCore
from brain.inference import GenerationResult
from brain.knowledge.sqlite_store import BrainSQLiteStore


def generation(text):
    return GenerationResult(text, 1, 1, 2, 0.01, 100)


def load_surface(filename, dependencies):
    with patch.dict(sys.modules, dependencies):
        spec = importlib.util.spec_from_file_location("phase03_fixture", filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


class UnifiedTests(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(TemporaryDirectory(dir=Path.cwd()))
        self.root = Path(path)
        self.store = BrainSQLiteStore(str(self.root / "fixture.db"))
        self.core = ShaliniBrainCore("fixture", store=self.store)
        self.factory = Mock(return_value=self.core)
        self.host = CoreHost("qwen", self.factory)
        self.addCleanup(self.host.close)
        self.enterContext(patch.multiple(config, BRAIN_CORE_ENABLED=True, STRICT_WRITE_TEXT_FILE=True,
                                         STRICT_WRITE_PROJECT_ROOT=str(self.root)))

    def session(self, source, ask=lambda *_: True):
        return UnifiedSession(self.host, source, ask)

    def test_cli_actual_subprocess(self):
        code = (
            "import config; config.BRAIN_CORE_ENABLED=True;"
            "from brain.knowledge import sqlite_store;"
            "sqlite_store.BrainSQLiteStore.__init__.__defaults__=(__import__('sys').argv[1],);"
            "import main; main.main()"
        )
        run = subprocess.run([sys.executable, "-c", code, str(self.root / "cli.db")],
                             input="6 * 7\nexit\n", text=True, encoding="utf-8", capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("SHALINI: 42", run.stdout)
        self.assertIn("Powering down", run.stdout)
        with BrainSQLiteStore(str(self.root / "cli.db"))._get_connection() as conn:
            self.assertEqual(conn.execute("SELECT status FROM tasks").fetchone()[0], "COMPLETED")

    def test_legacy_factory_when_disabled(self):
        with patch.object(config, "BRAIN_CORE_ENABLED", False), patch("brain.agent.Agent") as legacy, \
                patch("agents.orchestrator.Orchestrator") as orchestrator:
            self.assertIs(application_session("text", plain_legacy=True), legacy.return_value)
            self.assertIs(application_session("voice"), orchestrator.return_value)

    def test_exact_read_only_command_uses_core_policy_without_generation(self):
        with patch.object(self.core.backend, "generate") as inference:
            result = self.host.submit(self.session("voice").request("What time is it?"))
        self.assertEqual(result["execution_mode"], "DETERMINISTIC")
        self.assertEqual(result["task_status"], "COMPLETED")
        inference.assert_not_called()

    def test_core_history_is_per_session_and_task_journal_is_durable(self):
        a, b = self.session("text"), self.session("voice")
        with patch.object(self.core.backend, "generate", return_value=generation("one")) as generate:
            first = self.host.submit(a.request("alpha fixture"))
            self.host.submit(a.request("follow up"))
            self.assertIn("alpha fixture", repr(generate.call_args.args[0]))
            self.host.submit(b.request("other session"))
            self.assertNotIn("alpha fixture", repr(generate.call_args.args[0]))
        self.factory.assert_called_once()
        self.assertEqual(first["verification_status"], "NOT_PERFORMED")
        reopened = ShaliniBrainCore("fixture", tool_only=True, store=BrainSQLiteStore(self.store.db_path))
        try:
            recovered = reopened.recover_task(first["task_id"])
            self.assertEqual(recovered["task_status"], "COMPLETED")
            self.assertEqual(recovered["history"][0]["step_name"], "UNDERSTAND")
        finally:
            reopened.close()

    def test_both_sources_share_project_recall_and_exclude_decoy(self):
        text, voice = self.session("text"), self.session("voice")
        self.core.memories.save("semantic", "orchid", "orchid red", "fixture", verified=True)
        other = ShaliniBrainCore("other", store=self.store, tool_only=True)
        self.addCleanup(other.close)
        other.memories.save("semantic", "orchid", "orchid decoy", "fixture", verified=True)
        with patch.object(self.core.backend, "generate", return_value=generation("one")) as generate:
            for session in (text, voice, text):
                result = self.host.submit(session.request("orchid"))
                self.assertIn("orchid red", result["recalled_context"])
                self.assertNotIn("orchid decoy", repr(generate.call_args.args[0]))

    def test_voice_launcher_calls_actual_recognition_loop_and_output(self):
        say = Mock()
        wake = Mock()
        stt = Mock(last_lang="en")
        stt.transcribe.side_effect = [RuntimeError("audio error"), "6 * 7", "stop"]
        voice = load_surface("voice_main.py", {
            "ears.mic": SimpleNamespace(record_to_wav=Mock(return_value="fixture.wav")),
            "ears.stt": SimpleNamespace(STT=Mock(return_value=stt)),
            "ears.wakeword": SimpleNamespace(WakeWord=Mock(return_value=wake)),
            "voice.tts": SimpleNamespace(say=say),
        })
        with patch("brain.application._host", self.host):
            voice.main()
        self.assertEqual([args.args[0] for args in say.call_args_list],
                         ["Speech recognition failed. Please try again.", "42", "Until next time, boss!"])
        self.factory.assert_called_once()
        self.assertTrue(self.host._closed)

    def test_gui_text_handlers_share_process_host(self):
        from shalini_dashboard import ShaliniAPI as Dashboard
        from shalini_hud import ShaliniAPI as Hud
        from shalini_overlay import Overlay
        overlay = Overlay.__new__(Overlay)
        overlay._brain, overlay._lock = None, Lock()
        overlay._bubble = Mock()
        overlay.root = SimpleNamespace(after=lambda delay, callback: callback())
        with patch("brain.application._host", self.host):
            self.assertEqual(Dashboard().ask("6 * 7"), "42")
            self.assertEqual(Hud().ask("6 * 7"), "42")
            overlay._ask_worker("6 * 7")
            overlay._bubble.assert_called_once_with("42")
        self.factory.assert_called_once()

    def test_dashboard_unified_startup_does_not_fetch_weather(self):
        from shalini_dashboard import ShaliniAPI

        dashboard = ShaliniAPI()
        with patch.object(dashboard, "_open_meteo") as weather:
            self.assertEqual(dashboard.weather()["desc"], "offline")
            weather.assert_not_called()
            dashboard.weather(refresh=True)
            weather.assert_called_once()

    def test_overlay_drops_repeat_submission_while_request_is_pending(self):
        from shalini_overlay import Overlay

        overlay = Overlay.__new__(Overlay)
        overlay._ask_pending = False
        overlay._hide_ask = Mock()
        overlay._bubble = Mock()
        overlay.entry = SimpleNamespace(get=lambda: "6 * 7")
        with patch("shalini_overlay.threading.Thread") as worker:
            overlay._submit()
            overlay._submit()
            worker.assert_called_once()
            overlay._finish_ask("42")
            overlay._submit()
            self.assertEqual(worker.call_count, 2)

    def test_windows_playback_stops_and_removes_wav_on_interrupt(self):
        from voice import tts

        pcm = io.BytesIO()
        with wave.open(pcm, "wb") as wav:
            wav.setparams((1, 2, 8000, 10, "NONE", "not compressed"))
            wav.writeframes(b"\0" * 20)
        play = Mock()
        windows = SimpleNamespace(PlaySound=play, SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)
        with patch.dict(sys.modules, {"winsound": windows}), patch.object(tts, "sleep", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                tts._play_bytes(pcm.getvalue())
        self.assertEqual(play.call_args_list[0].args[1], 7)
        self.assertFalse(Path(play.call_args_list[0].args[0]).exists())
        self.assertEqual(play.call_args_list[1].args, (None, 0))

    @unittest.skipUnless(os.name == "nt", "Windows speech required")
    def test_livekit_can_synthesize_without_piper_or_cloud(self):
        from voice import tts

        with patch.object(tts.sarvam, "available", return_value=False), \
                patch.object(tts, "_load", side_effect=FileNotFoundError):
            audio = tts.synth_bytes('The answer is "forty two".')
        with wave.open(io.BytesIO(audio), "rb") as wav:
            self.assertGreater(wav.getnframes(), wav.getframerate() // 4)
            self.assertEqual(wav.getsampwidth(), 2)
            self.assertTrue(any(wav.readframes(wav.getnframes())))

    def test_wake_word_uses_configured_onnx_assets_without_downloading(self):
        from ears.wakeword import WakeWord

        factory = Mock()
        package = SimpleNamespace(utils=SimpleNamespace(download_models=Mock()))
        dependencies = {"openwakeword": package, "openwakeword.model": SimpleNamespace(Model=factory)}
        for name in ("hey_jarvis_v0.1.onnx", "melspectrogram.onnx", "embedding_model.onnx"):
            (self.root / name).touch()
        with patch.dict(sys.modules, dependencies), \
                patch.multiple(config, WAKEWORD_MODEL_DIR=str(self.root), WAKEWORD="hey_shalini"):
            wake = WakeWord()
        self.assertEqual(wake.active_key, "hey_jarvis_v0.1")
        self.assertEqual(factory.call_args.kwargs["inference_framework"], "onnx")
        self.assertEqual(factory.call_args.kwargs["wakeword_models"], [str(self.root / "hey_jarvis_v0.1.onnx")])
        package.utils.download_models.assert_not_called()

    def test_cancel_during_initialization_and_recall_prevents_generation(self):
        for step, target, name in (
            ("initialization", self.host, "_factory"),
            ("recall", self.core.memory, "context_data"),
        ):
            with self.subTest(step=step):
                start, release = Event(), Event()
                request = self.session("voice").request("Explain the project policy.")
                results = []
                original = getattr(target, name)

                def delayed(*args, **kwargs):
                    start.set()
                    if not release.wait(3):
                        raise TimeoutError("QA worker was not released")
                    return original(*args, **kwargs)

                with patch.object(target, name, side_effect=delayed), \
                        patch.object(self.core.backend, "generate") as generate:
                    worker = Thread(target=lambda: results.append(self.host.submit(request)))
                    worker.start()
                    try:
                        self.assertTrue(start.wait(2))
                        self.host.cancel(request)
                    finally:
                        release.set()
                        worker.join(3)
                    self.assertFalse(worker.is_alive())
                    self.assertEqual(results[0]["task_status"], "CANCELLED")
                    generate.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "NTFS writer required")
    def test_text_and_voice_policy_approval_denial_and_no_fallback(self):
        for source in ("text", "voice"):
            approved = self.session(source)
            denied = self.session(source, lambda *_: False)
            path = f"{source}.txt"
            payload = json.dumps({"tool": "write_text_file", "arguments": {"path": path, "content": "fixture"}})
            with patch.object(self.core.backend, "generate", return_value=generation(payload)), \
                    patch("tools.registry.dispatch", side_effect=AssertionError("legacy dispatch was reached")):
                self.assertEqual(self.host.submit(denied.request("Write the file"))["failure"], "approval_denied")
                self.assertFalse((self.root / path).exists())
                result = self.host.submit(approved.request("Write the file"))
                self.assertEqual(result["verification_status"], "VERIFIED", result)
                self.assertEqual((self.root / path).read_text(), "fixture")
                with patch.object(config, "STRICT_WRITE_TEXT_FILE", False):
                    result = self.host.submit(approved.request("Write the file"))
                    self.assertEqual(result["failure"], "tool_not_authorized")

    def test_denies_unapproved_destination_and_forbidden_proposal(self):
        voice = self.session("voice")
        for proposal, reason in (
            ({"tool": "write_text_file", "arguments": {"path": "../escaped.txt", "content": "fixture"}}, "unsafe_target"),
            ({"tool": "delete_file", "arguments": {}}, "tool_not_authorized"),
        ):
            with patch.object(self.core.backend, "generate", return_value=generation(json.dumps(proposal))):
                result = self.host.submit(voice.request("action"))
                self.assertEqual(result["failure"], reason)
                self.assertEqual(result["task_status"], "FAILED")

    def test_invalid_model_output_reports_failure(self):
        for text in (None, '{"tool":"write_text_file",'):
            with patch.object(self.core.backend, "generate", return_value=generation(text)):
                result = self.host.submit(self.session("text").request("action"))
            self.assertEqual(result["task_status"], "FAILED")
            self.assertEqual(result["verification_status"], "NOT_PERFORMED")
            self.assertFalse(result["fallback_used"])

    @unittest.skipUnless(os.name == "nt", "NTFS writer required")
    def test_typed_file_commands_use_exact_bytes_and_fresh_consent(self):
        confirm = Mock(side_effect=[False, True, True])
        session = UnifiedSession(self.host, "text", confirm=confirm, require_typed_writes=True)
        target = self.root / "typed note.txt"
        with patch.object(self.core.backend, "generate") as infer:
            duplicate = session.request('/write {"path":"wrong.txt","path":"typed note.txt","content":"bad"}')
            self.assertEqual(self.host.submit(duplicate)["failure"], "invalid_arguments")
            denied = self.host.submit(session.request('/write {"path":"typed note.txt","content":"old draft"}'))
            self.assertEqual(denied["failure"], "approval_denied")
            self.assertFalse(target.exists())
            created = self.host.submit(session.request('/write {"path":"typed note.txt","content":"café\\n"}'))
            self.assertEqual(created["verification_status"], "VERIFIED")
            self.assertEqual(target.read_bytes(), "café\n".encode())
            self.assertEqual(session.handle('/read {"path":"typed note.txt"}'), "café\n")
            self.assertEqual(self.host.submit(session.request('/read {"path":"../outside.txt"}'))["failure"],
                             "unsafe_target")
            overwritten = self.host.submit(session.request('/write {"path":"typed note.txt","content":"new"}'))
            self.assertEqual(overwritten["verification_status"], "VERIFIED")
            self.assertEqual(target.read_bytes(), b"new")
            os.link(target, self.root / "linked.txt")
            self.assertEqual(self.host.submit(session.request('/read {"path":"linked.txt"}'))["failure"],
                             "unsafe_target")
            infer.assert_not_called()
        previews = [call.args[1] for call in confirm.call_args_list]
        self.assertEqual([item["operation"] for item in previews], ["create", "create", "overwrite"])
        self.assertEqual(len({item["task"] for item in previews}), 3)
        self.assertEqual(len({item["content_sha256"] for item in previews}), 3)

    def test_text_surface_never_authorizes_bare_or_fenced_model_proposals(self):
        from tools.registry import dispatch_strict_write

        confirm = Mock(return_value=True)
        payload = '{"tool":"write_text_file","arguments":{"path":"invented.txt","content":"incorrect"}}'
        with patch("brain.application._host", self.host), \
                patch("tools.registry.dispatch_strict_write", wraps=dispatch_strict_write) as dispatch:
            chat = application_session("text", history_channel="terminal")
            chat.confirm = confirm
            for output in (payload, f"```json\n{payload}\n```"):
                with patch.object(self.core.backend, "generate", return_value=generation(output)):
                    result = self.host.submit(chat.request("Create a disposable note."))
                self.assertEqual(result["failure"], "typed_write_required")
                self.assertFalse(result["fallback_used"])
            dispatch.assert_not_called()
        confirm.assert_not_called()
        self.assertFalse((self.root / "invented.txt").exists())

    def test_typed_memory_and_text_history_survive_restart_and_scope(self):
        from dataclasses import replace

        session = UnifiedSession(self.host, "text", history_channel="terminal")
        response = session.handle('/remember {"title":"Juniper label","content":"Juniper is cobalt"}')
        memory_id = response.removesuffix(".").split()[-1]
        reply = replace(generation("stored reply"), execution_mode="GGUF_NEURAL")
        with patch.object(self.core.backend, "generate", return_value=reply):
            session.handle("first chat.")
            session.handle("second chat.")
            session.handle("third chat.")
        reopened = ShaliniBrainCore("fixture", store=BrainSQLiteStore(self.store.db_path))
        self.addCleanup(reopened.close)
        host = CoreHost("qwen", lambda: reopened)
        self.addCleanup(host.close)
        terminal = UnifiedSession(host, "text", history_channel="terminal")
        dashboard = UnifiedSession(host, "text", history_channel="dashboard")
        with patch.object(reopened.backend, "generate", return_value=reply) as generate:
            self.assertIn("[Model response · unverified]", terminal.handle("What is the Juniper label?"))
            messages = generate.call_args.args[0]
            self.assertIn("Juniper is cobalt", messages[0]["content"])
            self.assertEqual([message["content"] for message in messages[1:-1:2]], ["second chat.", "third chat."])
            dashboard.handle("What is the Juniper label?")
            self.assertEqual(len(generate.call_args.args[0]), 2)
        self.assertEqual(self.store.recent_text_turns("different-project", "terminal"), [])
        self.assertIn("cobalt", dashboard.handle("/recall Juniper"))
        self.assertEqual(self.store.recent_text_turns("fixture", "dashboard"), [])
        terminal.handle('/correct ' + json.dumps({"id": memory_id, "content": "Juniper is amber"}))
        self.assertIn("amber", dashboard.handle("/recall Juniper"))
        with patch.object(reopened.backend, "generate", return_value=reply) as generate:
            dashboard.handle("What is the Juniper label?")
            self.assertNotIn("cobalt", repr(generate.call_args.args[0]))
        terminal.handle("/forget " + memory_id)
        self.assertEqual(dashboard.handle("/recall Juniper"), "No matching project memory.")
        with patch.object(reopened.backend, "generate", return_value=reply) as generate:
            dashboard.handle("What is the Juniper label?")
            self.assertNotIn("amber", repr(generate.call_args.args[0]))
        terminal.handle("/clear-history")
        self.assertEqual(self.store.recent_text_turns("fixture", "terminal"), [])
        self.assertTrue(self.store.recent_text_turns("fixture", "dashboard"))

    def test_keyboard_interrupt_records_cancelled_and_allows_next_text_turn(self):
        chat = self.session("text")
        request = chat.request("Explain this policy.")
        with patch.object(self.core.backend, "generate", side_effect=KeyboardInterrupt):
            result = self.host.submit(request)
        self.assertEqual(result["task_status"], "CANCELLED")
        self.assertEqual(self.core.recover_task(request.request_id)["task_status"], "CANCELLED")
        self.assertEqual(chat.handle("6 * 7"), "42")

    def test_reproduced_fenced_voice_proposal_never_reaches_dispatch(self):
        transcript = "Create a file named voiceproof.txt with the exact content phase 3 audit."
        fenced = (
            '```json\n{"tool":"write_text_file","arguments":{"path":"voiceproof.txt",'
            '"content":"This is a test message for phase 3 audit."}}\n```'
        )
        confirmer = Mock(return_value=True)
        stt = Mock(last_lang="en")
        stt.transcribe.side_effect = [transcript, "stop"]
        say = Mock()
        voice = load_surface("voice_main.py", {
            "ears.mic": SimpleNamespace(record_to_wav=Mock(return_value="fixture.wav")),
            "ears.stt": SimpleNamespace(STT=Mock()),
            "ears.wakeword": SimpleNamespace(WakeWord=Mock()),
            "voice.tts": SimpleNamespace(say=say),
        })
        with patch.object(self.host, "submit", wraps=self.host.submit) as submit, \
                patch.object(self.core.backend, "generate", return_value=generation(fenced)) as generate, \
                patch("tools.registry.dispatch_strict_write") as strict_dispatch, \
                patch("tools.registry.dispatch") as legacy_dispatch:
            voice._voice_loop(Mock(), stt, self.session("voice", confirmer))
        submit.assert_called_once()
        request = submit.call_args.args[0]
        self.assertEqual((request.content, request.source, request.language), (transcript, "voice", "en"))
        self.assertEqual(generate.call_args.args[0][-1], {"role": "user", "content": transcript})
        say.assert_any_call(fenced)
        confirmer.assert_not_called()
        strict_dispatch.assert_not_called()
        legacy_dispatch.assert_not_called()
        journal = self.core.recover_task(request.request_id)
        self.assertNotIn("AUTHORIZE_PROPOSAL", [row["step_name"] for row in journal["history"]])
        self.assertFalse((self.root / "voiceproof.txt").exists())

    @unittest.skipUnless(os.name == "nt", "NTFS writer required")
    def test_bare_voice_proposal_with_changed_content_requires_trusted_consent(self):
        transcript = "Create a file named voiceproof.txt with the exact content phase 3 audit."
        invented = "This is a sample text for phase 3 audit."
        payload = json.dumps({
            "tool": "write_text_file", "arguments": {"path": "voiceproof.txt", "content": invented},
        })
        confirmer = Mock(return_value=False)
        request = self.session("voice", confirmer).request(transcript, "en")
        with patch.object(self.core.backend, "generate", return_value=generation(payload)):
            result = self.host.submit(request)
        confirmer.assert_called_once()
        tool, preview, source = confirmer.call_args.args
        self.assertEqual((tool, source), ("write_text_file", "voice"))
        self.assertEqual(Path(preview["destination"]), self.root / "voiceproof.txt")
        self.assertEqual(preview["content_sha256"], sha256(invented.encode("utf-8")).hexdigest())
        self.assertEqual((result["task_status"], result["failure"]), ("FAILED", "approval_denied"))
        self.assertFalse(result["fallback_used"])
        self.assertFalse((self.root / "voiceproof.txt").exists())

    def test_voice_cancellation_blocks_pending_approval(self):
        async def run():
            ready, release, completed = Event(), Event(), Event()

            def confirm(*_):
                ready.set()
                release.wait(5)
                return True

            voice = self.session("voice", confirm)
            payload = '{"tool":"write_text_file","arguments":{"path":"pending.txt","content":"fixture"}}'
            original = self.core.submit

            def submit(request):
                try:
                    return original(request)
                finally:
                    completed.set()

            with patch.object(self.core.backend, "generate", return_value=generation(payload)), \
                    patch.object(self.core, "submit", side_effect=submit):
                task = asyncio.create_task(voice.handle_async("Write the file"))
                try:
                    self.assertTrue(await asyncio.to_thread(ready.wait, 3))
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                finally:
                    release.set()
                    self.assertTrue(await asyncio.to_thread(completed.wait, 3))
            self.assertFalse((self.root / "pending.txt").exists())
        if os.name != "nt":
            self.skipTest("NTFS writer required")
        asyncio.run(run())

    def test_next_voice_turn_waits_for_cancelled_predecessor_to_release_slot(self):
        async def run():
            started, release = Event(), Event()
            voice = self.session("voice")

            def delayed(*args, **kwargs):
                started.set()
                self.assertTrue(release.wait(3))
                return generation("stale")

            with patch.object(self.core.backend, "generate", side_effect=delayed):
                first = asyncio.create_task(voice.handle_async("Explain this policy."))
                try:
                    self.assertTrue(await asyncio.to_thread(started.wait, 2))
                    first.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await first
                    second = asyncio.create_task(voice.handle_async("6 * 7"))
                    await asyncio.sleep(0.05)
                    self.assertFalse(second.done())
                    release.set()
                    self.assertEqual(await asyncio.wait_for(second, 2), "42")
                finally:
                    release.set()
        asyncio.run(run())

    def test_livekit_entry_and_actual_chunk_adapter_with_transport_fixtures(self):
        class Stream:
            def __init__(stream, llm, *, chat_ctx, tools, conn_options):
                stream._chat_ctx = chat_ctx
                stream._event_ch = SimpleNamespace(send_nowait=Mock())

        llm = SimpleNamespace(
            LLM=object, LLMStream=Stream,
            ChatChunk=lambda **kwargs: SimpleNamespace(**kwargs),
            ChoiceDelta=lambda **kwargs: SimpleNamespace(**kwargs),
        )
        agents = SimpleNamespace(
            APIConnectOptions=object, llm=llm, stt=SimpleNamespace(STT=object),
            tts=SimpleNamespace(TTS=object, ChunkedStream=object),
        )
        dependencies = {"livekit": SimpleNamespace(rtc=Mock()), "livekit.agents": agents,
                        "ears.stt": SimpleNamespace(STT=Mock()), "voice.tts": Mock()}
        adapters = load_surface("voice/livekit_adapters.py", dependencies)
        session = SimpleNamespace(start=AsyncMock(), on=lambda _: lambda callback: callback)
        agents.Agent = Mock()
        agents.AgentSession = Mock(return_value=session)
        agents.JobContext = object
        agents.WorkerOptions = Mock()
        agents.cli = Mock()
        dependencies["livekit.plugins"] = SimpleNamespace(silero=SimpleNamespace(VAD=Mock()))
        dependencies["voice.livekit_adapters"] = adapters
        live = load_surface("shalini_live.py", dependencies)
        live.ShaliniSTT = Mock(return_value=SimpleNamespace(last_lang="en"))
        live.ShaliniTTS = Mock()
        context = SimpleNamespace(connect=AsyncMock(), add_shutdown_callback=Mock(), room=object())

        async def run():
            with patch("brain.application._host", self.host):
                await live.entrypoint(context)
                options = agents.AgentSession.call_args.kwargs["turn_handling"]
                self.assertEqual(options["interruption"]["mode"], "vad")
                self.assertFalse(options["preemptive_generation"]["enabled"])
                adapter = agents.AgentSession.call_args.kwargs["llm"]
                stream = adapter.chat(chat_ctx=SimpleNamespace(
                    items=[SimpleNamespace(role="user", text_content="6 * 7")],
                ))
                await stream._run()
                chunk = stream._event_ch.send_nowait.call_args.args[0]
                self.assertEqual(chunk.delta.content, "42")
                shutdown = context.add_shutdown_callback.call_args.args[0]
                await shutdown()
        asyncio.run(run())
        self.assertEqual(self.session("text").handle("6 * 7"), "42")
        self.factory.assert_called_once()

    def test_startup_backend_preference_busy_timeout_and_close(self):
        session = self.session("text")
        from dataclasses import replace
        result = self.host.submit(replace(session.request("go"), model_preference="t1"))
        self.assertEqual(result["failure"], "backend_preference_mismatch")
        self.factory.assert_not_called()
        missing = CoreHost("t1", Mock(side_effect=ValueError("missing checkpoint")))
        self.assertEqual(missing.submit(session.request("go"))["failure"], "backend_startup_failed")
        start, release = Event(), Event()
        results = []

        def wait(*_, **__):
            start.set()
            release.wait(3)
            raise TimeoutError("fixture timeout")

        with patch.object(self.core.backend, "generate", side_effect=wait):
            worker = Thread(target=lambda: results.append(self.host.submit(session.request("work"))))
            worker.start()
            try:
                self.assertTrue(start.wait(2))
                self.assertEqual(self.host.submit(self.session("voice").request("other"))["failure"], "busy")
            finally:
                release.set()
                worker.join(3)
        self.assertEqual(results[0]["failure"], "TimeoutError")
        self.assertEqual(results[0]["verification_status"], "NOT_PERFORMED")
        self.host.close()
        self.assertEqual(self.host.submit(session.request("after shutdown"))["failure"], "closed")
