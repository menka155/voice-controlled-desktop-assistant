"""AI-Based Voice-Controlled Desktop Assistant: Tkinter entry point."""
import queue
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

try:
    from automation import execute
    from nlp_engine import IntentClassifier
except ImportError as error:
    raise SystemExit(f"Missing dependency: {error.name}. Run: pip install -r requirements.txt")
from assistant_utils import AssistantError, log
from speech_engine import Speaker, SpeechRecognizer


class AssistantApp:
    def __init__(self, root):
        self.root = root
        self.classifier = IntentClassifier()
        self.recognizer = SpeechRecognizer()
        self.speaker = Speaker()
        self.events = queue.Queue()  # worker thread -> GUI thread
        self.stop_flag = threading.Event()
        self.worker = None
        self._build_ui()
        self._poll()

    def _build_ui(self):
        self.root.title("Desktop Voice Assistant")
        self.root.geometry("640x560")
        if self.root.tk.call("tk", "windowingsystem") == "win32":
            self.root.state("zoomed")
        frame = ttk.Frame(self.root, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="AI-Based Voice-Controlled Desktop Assistant",
                  font=("Segoe UI", 15, "bold")).pack()
        self.status = tk.StringVar(value="Status: Ready")
        self.heard = tk.StringVar(value="You said: -")
        self.reply = tk.StringVar(value="Assistant: -")
        for variable in (self.status, self.heard, self.reply):
            ttk.Label(frame, textvariable=variable, wraplength=600).pack(anchor="w", pady=4)

        buttons = ttk.Frame(frame)
        buttons.pack(pady=8)
        for label, action in (("Start Listening", self.start), ("Stop Listening", self.stop),
                              ("Clear Conversation", self.clear)):
            ttk.Button(buttons, text=label, command=action).pack(side="left", padx=4)

        ttk.Label(frame, text="Or type a command and press Enter:").pack(anchor="w")
        self.entry = ttk.Entry(frame)
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", self.typed)
        ttk.Label(frame, text="Command history").pack(anchor="w", pady=(8, 0))
        self.history = scrolledtext.ScrolledText(frame, height=12, state="disabled", wrap="word")
        self.history.pack(fill="both", expand=True)

    def start(self):
        if self.worker and self.worker.is_alive():
            self.status.set("Status: Microphone is busy. Try again in a few seconds.")
            return
        self.stop_flag = threading.Event()
        self.status.set("Status: Preparing microphone...")
        self.worker = threading.Thread(target=self._listen_loop, args=(self.stop_flag,), daemon=True)
        self.worker.start()

    def stop(self):
        self.stop_flag.set()
        self.status.set("Status: Stopped")

    def _listen_loop(self, stop):
        try:
            self.recognizer.calibrate()
            while not stop.is_set():
                self.events.put(("status", "Listening..."))
                try:
                    text = self.recognizer.listen()
                except AssistantError as error:
                    if "unclear" not in str(error):
                        raise
                    self.events.put(("status", str(error)))
                    stop.wait(1.5)
                    continue
                if stop.is_set():
                    break
                if text is None:
                    self.events.put(("status", "No speech detected, still listening..."))
                    continue
                finished = threading.Event()
                self.events.put(("command", (text, finished, stop)))
                finished.wait()  # don't listen while acting or speaking
        except AssistantError as error:
            self.events.put(("error", str(error)))
        except Exception:
            log.exception("Listening failed")
            self.events.put(("error", "Listening stopped because of an unexpected error."))

    def _poll(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "command":
                    text, finished, stop = data
                    spoken = None
                    if not stop.is_set():
                        spoken = self.handle(text)
                    self._release(spoken, finished)
                else:
                    self.status.set(f"Status: {data}")
                    if kind == "error":
                        self.reply.set(f"Assistant: {data}")
                        self.speaker.say(data)
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _release(self, spoken, finished):
        """Let the listener continue once speech is over, without blocking the window."""
        if spoken and not spoken.is_set():
            self.root.after(100, self._release, spoken, finished)
        else:
            finished.set()

    def handle(self, text):
        self.heard.set(f"You said: {text}")
        try:
            command = self.classifier.interpret(text)
            response = execute(command, self.confirm)
        except AssistantError as error:
            response = str(error)
        except Exception:
            log.exception("Command failed")
            response = "Something went wrong while doing that."
        self.reply.set(f"Assistant: {response}")
        self._write(f"You: {text}\nAssistant: {response}\n\n")
        return self.speaker.say(response)

    def typed(self, _event):
        text = self.entry.get().strip()
        if text:
            self.entry.delete(0, "end")
            self.handle(text)

    def confirm(self, question):
        return messagebox.askyesno("Confirm", question, default="no", icon="warning")

    def _write(self, text):
        self.history.configure(state="normal")
        self.history.insert("end", text)
        self.history.configure(state="disabled")
        self.history.see("end")

    def clear(self):
        self.history.configure(state="normal")
        self.history.delete("1.0", "end")
        self.history.configure(state="disabled")
        self.heard.set("You said: -")
        self.reply.set("Assistant: -")


if __name__ == "__main__":
    window = tk.Tk()
    AssistantApp(window)
    window.mainloop()
