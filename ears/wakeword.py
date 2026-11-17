"""Wake word — 'Hey Shalini' via openWakeWord (CPU, offline, no GPU).

Supports custom ONNX models (e.g. voices/hey_shalini.onnx). If a custom model
has not been trained yet, it warns and falls back safely so the application
can run without crashing.
"""

import os
from pathlib import Path
import sys

import config


class WakeWord:
    def __init__(self):
        import openwakeword
        from openwakeword.model import Model

        model_target = config.WAKEWORD
        self.active_key = model_target
        if config.WAKEWORD_MODEL_DIR:
            directory = Path(config.WAKEWORD_MODEL_DIR)
            model = directory / f"{model_target}.onnx"
            if not model.is_file():
                model = directory / "hey_jarvis_v0.1.onnx"
            assets = [model, directory / "melspectrogram.onnx", directory / "embedding_model.onnx"]
            missing = [asset.name for asset in assets if not asset.is_file()]
            if missing:
                raise FileNotFoundError(f"Missing offline wake-word assets in {directory}: {', '.join(missing)}")
            self.model = Model(wakeword_models=[str(model)], inference_framework="onnx",
                               melspec_model_path=str(assets[1]), embedding_model_path=str(assets[2]))
            self.active_key = model.stem
            return

        openwakeword.utils.download_models()  # fetches the default models for compatibility

        # Check for custom local model file (e.g. voices/hey_shalini.onnx or hey_shalini.onnx)
        custom_paths = [
            os.path.join("voices", f"{model_target}.onnx"),
            f"{model_target}.onnx",
            os.path.join("assets", f"{model_target}.onnx"),
        ]
        custom_file = next((p for p in custom_paths if os.path.exists(p)), None)

        if custom_file:
            print(f"[wakeword] Loaded custom wake-word model: {custom_file}")
            self.model = Model(wakeword_models=[custom_file])
            self.active_key = os.path.splitext(os.path.basename(custom_file))[0]
        else:
            # Check if requested model is in standard openWakeWord models
            try:
                self.model = Model(wakeword_models=[model_target])
            except Exception:
                # Custom model not yet trained/downloaded: fallback to hey_jarvis
                fallback = "hey_jarvis"
                print(
                    f"[wakeword] Notice: '{model_target}.onnx' not found. "
                    f"Falling back to '{fallback}' trigger temporarily. "
                    f"See docs/VOICE.md for instructions to train/deploy 'Hey Shalini'.",
                    file=sys.stderr,
                )
                self.model = Model(wakeword_models=[fallback])
                self.active_key = fallback

    def wait(self):
        """Block until wake word is heard, then return."""
        import numpy as np
        import sounddevice as sd

        with sd.InputStream(samplerate=config.SAMPLE_RATE, channels=1, dtype="int16") as stream:
            while True:
                audio, _ = stream.read(1280)  # 80 ms frames at 16 kHz
                scores = self.model.predict(np.asarray(audio).flatten())
                if scores.get(self.active_key, 0) > config.WAKEWORD_THRESHOLD:
                    self.model.reset()
                    return
