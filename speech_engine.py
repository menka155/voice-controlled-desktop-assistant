"""Microphone capture, offline Vosk recognition and offline text-to-speech."""
import json
import platform
import queue
import threading
from pathlib import Path

from assistant_utils import AssistantError, log

MODEL_DIR = Path(__file__).parent / "model"


# Commands the recognizer should expect (improves accuracy a lot)
COMMANDS = [
    "open get hub", "open stack over flow", "battery status",
    "open note pad", "open calculator", "open file explorer", "open browser",
    "open you tube", "open google", "open wikipedia", "open git hub",
    "what time is it", "what is the date", "system information",
    "increase volume", "volume up", "decrease volume", "volume down",
    "shut down the computer", "restart the computer", "cancel shut down",
    "help", "[unk]",
]


class SpeechRecognizer:
    def __init__(self):
        self.sr = self.model = self.recognizer = None

    def load(self):
        """Load libraries and model once, with a clear message if anything is missing."""
        if self.model:
            return
        try:
            import speech_recognition as sr
            import vosk
        except ImportError as error:
            raise AssistantError(f"Missing dependency: {error.name}. Run pip install -r requirements.txt") from error
        if not (MODEL_DIR / "am").is_dir():
            raise AssistantError(f"Offline model not found. Extract a Vosk model into {MODEL_DIR}")
        try:
            vosk.SetLogLevel(-1)
            self.model = vosk.Model(str(MODEL_DIR))
        except Exception as error:
            raise AssistantError("The offline model could not be loaded. Download it again.") from error
        self.sr, self.vosk, self.recognizer = sr, vosk, sr.Recognizer()

    def _microphone(self):
        try:
            return self.sr.Microphone(sample_rate=16000)
        except (AttributeError, OSError) as error:
            raise AssistantError("Microphone unavailable. Check PyAudio and your input device.") from error

    def calibrate(self):
        self.load()
        try:
            with self._microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
        except (AttributeError, OSError) as error:
            raise AssistantError("Cannot open the microphone. Check permissions.") from error

    def listen(self):
        """Return recognized text, or None if nobody spoke."""
        try:
            with self._microphone() as source:
                audio = self.recognizer.listen(source, timeout=4, phrase_time_limit=7)
        except self.sr.WaitTimeoutError:
            return None
        except (AttributeError, OSError) as error:
            raise AssistantError("Microphone error. Reconnect it and try again.") from error
        raw = audio.get_raw_data(convert_rate=16000, convert_width=2)

        def decode(*grammar):
            decoder = self.vosk.KaldiRecognizer(self.model, 16000, *grammar)
            decoder.AcceptWaveform(raw)
            return json.loads(decoder.FinalResult()).get("text", "")

        text = decode(json.dumps(COMMANDS))
        if not text or "[unk]" in text:
            text = decode()
        if not text:
            raise AssistantError("Sorry, that was unclear. Please repeat.")
        return text


class Speaker:
    """One background thread owns text-to-speech so the window never freezes."""

    def __init__(self):
        self.jobs = queue.Queue()
        threading.Thread(target=self._work, daemon=True).start()

    def say(self, text):
        done = threading.Event()
        self.jobs.put((text, done))
        return done

    def _work(self):
        if platform.system() == "Windows":
            import ctypes
            ctypes.windll.ole32.CoInitialize(None)
        while True:
            text, done = self.jobs.get()
            try:
                import pyttsx3
                engine = pyttsx3.init()
                engine.setProperty("rate", 170)
                engine.say(text)
                engine.runAndWait()
                engine.stop()
                del engine  # a fresh engine avoids the "speaks only once" problem
            except Exception as error:
                log.warning("Text-to-speech failed: %s", error)
            finally:
                done.set()
