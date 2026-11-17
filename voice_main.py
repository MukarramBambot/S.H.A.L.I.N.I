"""SHALINI — voice mode (Phase 4/5): wake → listen → think → speak.

Needs a microphone + speakers and the voice libs installed. Loads the STT and
wake-word models on start (the first run downloads them). The brain and tools are
exactly the same as text mode — voice is just the wrapper.

Run:  py voice_main.py
"""

import sys

sys.stdout.reconfigure(encoding="utf-8")

import config
from brain.application import application_session, close_application
from ears.mic import record_to_wav
from ears.stt import STT
from ears.wakeword import WakeWord
from voice.tts import say


def main():
    print("Loading voice stack...")
    wake = WakeWord()
    stt = STT()
    shalini = application_session("voice")
    backend = config.BRAIN_CORE_BACKEND if config.BRAIN_CORE_ENABLED else config.MODEL
    phrase = getattr(wake, "active_key", config.WAKEWORD).removesuffix("_v0.1").replace("_", " ")
    print(f"Ready. Say '{phrase}' to wake me (brain: {backend}).", flush=True)
    try:
        if config.BRAIN_CORE_ENABLED:
            print("Press Ctrl+C during a spoken reply to stop it and return to wake mode.", flush=True)
        _voice_loop(wake, stt, shalini)
    finally:
        close_application()


def _voice_loop(wake, stt, shalini):
    while True:
        wake.wait()
        print("listening...")
        try:
            text = stt.transcribe(record_to_wav())
        except Exception:
            if not config.BRAIN_CORE_ENABLED:
                raise
            say("Speech recognition failed. Please try again.")
            continue
        print("you:", text)
        if not text:
            continue
        if text.lower().strip(" .") in {"exit", "quit", "stop", "goodbye", "good bye"}:
            say("Until next time, boss!")
            break
        try:
            reply = shalini.handle(text, lang=stt.last_lang)  # reply in the spoken language
        except Exception as e:
            print("SHALINI: (error)", e)
            say("My apologies, boss — I had trouble just then. Please try again.")
            continue
        print("SHALINI:", reply)
        try:
            say(reply)
        except KeyboardInterrupt:
            if not config.BRAIN_CORE_ENABLED:
                raise
            print("Reply interrupted. Listening for the wake phrase.", flush=True)


if __name__ == "__main__":
    main()
