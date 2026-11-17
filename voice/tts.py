"""Voice — text-to-speech. Sarvam (Indian languages) first, local Piper fallback.

The reply's language is read from its script: Kannada → kn, Devanagari → hi, else en.
Sarvam (if a key is set) speaks all three naturally — including Kannada, which the local
Piper voices can't. Without Sarvam it falls back to Piper (British for English, Indian for
Hindi) and finally the built-in Windows voice. More Piper voices: huggingface.co/rhasspy/piper-voices.
"""

import io
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import wave

import config
from voice import sarvam

_voices = {}
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")   # Hindi
_KANNADA = re.compile(r"[ಀ-೿]")      # Kannada


def _lang_of(text: str) -> str:
    if _KANNADA.search(text):
        return "kn"
    if _DEVANAGARI.search(text):
        return "hi"
    return "en"


def say(text: str):
    if not text:
        return
    lang = _lang_of(text)
    # Sarvam first (natural Indian voices incl. Kannada); else the local stack.
    if sarvam.available():
        audio = sarvam.tts(text, lang)
        if audio:
            _play_bytes(audio)
            return
    _piper(text, lang)


def synth_bytes(text: str):
    """Return WAV bytes from Sarvam, Piper or Windows speech without playing them."""
    if not text:
        return None
    lang = _lang_of(text)
    if sarvam.available():
        audio = sarvam.tts(text, lang)
        if audio:
            return audio
    if lang != "kn":
        try:
            path = config.PIPER_MODEL_HI if lang == "hi" else config.PIPER_MODEL
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav_file:
                _load(path).synthesize_wav(text, wav_file)
            return buf.getvalue()
        except Exception:
            if os.name != "nt":
                return None
    if os.name == "nt":
        with TemporaryDirectory(prefix="shalini-speech-") as directory:
            wav_path = Path(directory) / "speech.wav"
            _say_windows(text, wav_path)
            return wav_path.read_bytes()
    return None


def _play_bytes(wav_bytes: bytes):
    import winsound
    with open("_tts.wav", "wb") as f:
        f.write(wav_bytes)
    winsound.PlaySound("_tts.wav", winsound.SND_FILENAME)  # blocks until done


def _load(path):
    if path not in _voices:
        from piper import PiperVoice
        _voices[path] = PiperVoice.load(path)
    return _voices[path]


def _piper(text: str, lang: str):
    # Piper has no Kannada voice, so Kannada without Sarvam goes to the Windows voice.
    if lang == "kn":
        _say_windows(text)
        return
    try:
        import winsound
        path = config.PIPER_MODEL_HI if lang == "hi" else config.PIPER_MODEL
        with wave.open("_tts.wav", "wb") as wav_file:
            _load(path).synthesize_wav(text, wav_file)
        winsound.PlaySound("_tts.wav", winsound.SND_FILENAME)
    except Exception:
        _say_windows(text)  # fall back to the built-in voice if Piper fails


def _say_windows(text: str, wav_path: Path | None = None):
    text = text.replace("\x00", " ").strip()
    if not text:
        raise ValueError("Windows speech requires nonempty text.")
    subprocess.run([
        "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
        "$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Speech; "
        "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "try { if ($env:SHALINI_SPEECH_WAV) { $voice.SetOutputToWaveFile($env:SHALINI_SPEECH_WAV) }; "
        "$voice.Speak($env:SHALINI_SPEECH_TEXT) } finally { $voice.Dispose() }",
    ], env={**os.environ, "SHALINI_SPEECH_TEXT": text,
            "SHALINI_SPEECH_WAV": str(wav_path) if wav_path else ""},
        check=True, timeout=60)
