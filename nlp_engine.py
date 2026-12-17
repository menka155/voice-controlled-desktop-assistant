"""Local intent classification (TF-IDF + logistic regression) and entity extraction."""
import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from assistant_utils import clean_text

# intent: (words of which at least one must be present, training examples)
INTENTS = {
    "open_browser": (r"browser|internet", "open browser|launch the browser|start web browser|open the internet"),
    "open_notepad": (r"note ?pad|text editor", "open notepad|launch notepad|start note pad|open text editor"),
    "open_calculator": (r"calculator", "open calculator|launch the calculator|start calculator|i need a calculator"),
    "open_explorer": (r"explorer|file manager|(open|show) (my )?(files|folder)", "open file explorer|show my files|open file manager|open my folder"),
    "time": (r"time|clock", "what time is it|tell me the current time|time please|check the clock"),
    "date": (r"date|day|today", "what is the date|tell me today's date|which day is it|what day is today"),
    "system_info": (r"system|cpu|memory|ram|battery|disk", "system information|tell me system info|cpu usage|how much memory is used|battery status|disk space"),
    "volume_up": (r"volume|sound|louder", "increase volume|volume up|make it louder|turn up the sound"),
    "volume_down": (r"volume|sound|quieter", "decrease volume|volume down|make it quieter|turn down the sound|lower the volume"),
    "shutdown": (r"shut ?down|power off|turn off (the |my )?(computer|pc|system)", "shutdown|shut down the computer|power off the system|turn off my pc"),
    "restart": (r"restart|reboot", "restart|restart the computer|reboot the system|restart my pc"),
    "cancel_shutdown": (r"cancel|abort", "cancel shutdown|abort restart|cancel the shut down|abort shutting down"),
    "help": (r"help|can you do", "help|what can you do|show help|i need help"),
}


@dataclass
class Command:
    intent: str
    entity: str = ""


class IntentClassifier:
    def __init__(self, threshold=0.25):
        self.threshold = threshold
        texts, labels = [], []
        for intent, (_, examples) in INTENTS.items():
            for example in examples.split("|"):
                texts.append(example)
                labels.append(intent)
        self.model = make_pipeline(
            TfidfVectorizer(ngram_range=(1, 2)),
            LogisticRegression(C=20, max_iter=1000),
        )
        self.model.fit(texts, labels)

    def interpret(self, text):
        text = clean_text(text)
        text = re.sub(r"^(please |can you |could you )+|( please)$", "", text)
        if not text or re.search(r"\b(don't|do not|never|not)\b", text):
            return Command("unknown")

        # Commands carrying free text are matched by pattern.
        match = re.match(r"(?:search(?: for| about)?|google|look up) (.+)", text)
        if match:
            return Command("search", match.group(1))
        match = re.match(r"(?:open|go to|visit) (?:the )?(?:website )?(.+)", text)
        if match:
            target = re.sub(r" (website|site)$", "", match.group(1)).replace(" dot ", ".")
            apps = r"browser|internet|note ?pad|text editor|calculator|explorer|file|folder"
            if not re.search(apps, target):
                return Command("website", target)

        probabilities = self.model.predict_proba([text])[0]
        best = probabilities.argmax()
        intent = str(self.model.classes_[best])
        # Volume direction is decided by explicit words, not by similarity.
        if re.search(r"\b(volume|sound|louder|quieter)\b", text):
            if re.search(r"\b(increase|raise|up|louder)\b", text):
                return Command("volume_up")
            if re.search(r"\b(decrease|reduce|lower|down|quieter)\b", text):
                return Command("volume_down")
        # Both a confident score and a relevant keyword are required.
        if probabilities[best] < self.threshold or not re.search(rf"\b({INTENTS[intent][0]})\b", text):
            return Command("unknown")
        return Command(intent)
