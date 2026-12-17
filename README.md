# AI-Based Voice-Controlled Desktop Assistant

An offline voice assistant written in Python. Vosk converts speech to text, a scikit-learn model (TF-IDF + logistic regression) finds the intent, and only allowlisted actions are performed. Built for Windows.

## Features
- Open Notepad, Calculator, File Explorer, the browser and approved websites
- Time, date, system information, volume control, web search
- Shutdown and restart only after on-screen confirmation
- Tkinter window with command history; commands can also be typed

## Setup (Python 3.12)
```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```
Download `vosk-model-small-en-us-0.15` from https://alphacephei.com/vosk/models, extract it into this folder and rename it to `model` (so that `model\am` exists).

## Run
```
.venv\Scripts\python main.py
```

## Example commands
"open note pad", "open calculator", "what time is it", "volume up", "battery status", "open you tube", "search for python"

## Files
| File | Purpose |
|---|---|
| main.py | User interface |
| speech_engine.py | Speech recognition and text-to-speech |
| nlp_engine.py | Intent classification |
| automation.py | Safe desktop actions |
| assistant_utils.py | Helpers, errors, logging |

## Note
Recognition and speech run locally, with no API keys. Internet is needed for setup and for opening web pages.
