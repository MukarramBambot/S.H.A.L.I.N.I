"""SHALINI — the assistant loop (text-first).

Phase 1 gave it a voice in text. Phase 2 gives it hands: it can now call tools
(tell the time, open an app, open a website, search the web) whenever your request
needs a real action — and Phase 3 adds full browser control.

Run it:
    .venv\\Scripts\\activate          (once per terminal, to use the project's venv)
    py main.py
Type to chat. Say 'exit', 'quit', or 'bye' — or press Ctrl+C — to leave.
"""

import sys

import config
from brain.application import application_session, close_application

# Windows terminals default to cp1252, which crashes on the em-dashes / smart quotes
# SHALINI naturally produces. Force UTF-8 so replies never blow up mid-sentence.
sys.stdout.reconfigure(encoding="utf-8")


def main():
    shalini = application_session("text", plain_legacy=not getattr(config, "ORCHESTRATOR_ENABLED", True),
                                  history_channel="terminal", on_progress=print)
    respond = shalini.handle if hasattr(shalini, "handle") else shalini.run
    backend = config.BRAIN_CORE_BACKEND if config.BRAIN_CORE_ENABLED else config.MODEL
    print(f"SHALINI online — brain: {backend}. (type 'exit' to leave)\n")
    if config.BRAIN_CORE_ENABLED:
        print("Use /help for local text commands.\n")
    try:
        _chat_loop(respond)
    finally:
        if hasattr(shalini,"cancel_pending"):shalini.cancel_pending()
        close_application()


def _chat_loop(respond):
    while True:
        try:
            user_text = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSHALINI: Catch ya later, boss!")
            break

        if not user_text:
            continue
        if user_text.lower() in {"exit", "quit", "bye"}:
            print("SHALINI: Powering down. Catch ya later, boss!")
            break

        try:
            reply = respond(user_text)
        except KeyboardInterrupt:
            owner=getattr(respond,"__self__",None)
            if hasattr(owner,"cancel_pending"):owner.cancel_pending()
            break
        except Exception as e:
            # Most common cause: Ollama server not running, or the model in
            # config.py isn't pulled. The message says which.
            print(f"SHALINI: I hit a snag, boss — {e}\n")
            continue

        print(f"SHALINI: {reply}\n")


if __name__ == "__main__":
    main()
