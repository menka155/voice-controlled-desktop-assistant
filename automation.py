"""Allowlisted desktop actions. Recognized speech is never run as a command."""
import ctypes
import os
import platform
import shutil
import subprocess
import webbrowser
from urllib.parse import quote_plus

import psutil

from assistant_utils import AssistantError, current_date, current_time

OS = platform.system()

# Only these websites may be opened. Add your own here.
WEBSITES = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "wikipedia": "https://www.wikipedia.org",
    "github": "https://github.com",
    "stack overflow": "https://stackoverflow.com",
    "python": "https://www.python.org",
}
ALIASES = {"you tube": "youtube", "git hub": "github",
           "get hub": "github", "stack over flow": "stack overflow"}

# Fixed commands per operating system; the first installed one is used.
APPS = {
    "open_notepad": ("Notepad", {"Windows": [["notepad.exe"]], "Darwin": [["open", "-a", "TextEdit"]],
                                 "Linux": [["gedit"], ["gnome-text-editor"], ["kate"], ["mousepad"]]}),
    "open_calculator": ("Calculator", {"Windows": [["calc.exe"]], "Darwin": [["open", "-a", "Calculator"]],
                                       "Linux": [["gnome-calculator"], ["kcalc"], ["galculator"]]}),
    "open_explorer": ("File Explorer", {"Windows": [["explorer.exe"]], "Darwin": [["open", "."]],
                                        "Linux": [["xdg-open", "."]]}),
}
POWER = {
    "Windows": {"shutdown": ["shutdown", "/s", "/t", "30"], "restart": ["shutdown", "/r", "/t", "30"],
                "cancel_shutdown": ["shutdown", "/a"]},
    "Linux": {"shutdown": ["shutdown", "-h", "+1"], "restart": ["shutdown", "-r", "+1"],
              "cancel_shutdown": ["shutdown", "-c"]},
}
HELP = ("Try: open notepad, open calculator, open file explorer, open browser, open youtube, "
        "search for something, time, date, system information, volume up or down, "
        "shutdown, restart, or cancel shutdown.")


def _run(command):
    try:
        subprocess.run(command, check=True, timeout=10, capture_output=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise AssistantError("That action failed. It may be unsupported or need permission.") from error


def open_url(url):
    if not webbrowser.open(url):
        raise AssistantError("I could not open a web browser.")


def open_app(intent):
    name, commands = APPS[intent]
    for command in commands.get(OS, []):
        if shutil.which(command[0]):
            try:
                subprocess.Popen(command, cwd=os.path.expanduser("~"))
            except OSError as error:
                raise AssistantError(f"I could not open {name}.") from error
            return f"Opening {name}."
    raise AssistantError(f"{name} was not found on this computer.")


def change_volume(up):
    if OS == "Windows":
        key = 0xAF if up else 0xAE  # virtual volume keys
        for _ in range(5):
            ctypes.windll.user32.keybd_event(key, 0, 0, 0)
            ctypes.windll.user32.keybd_event(key, 0, 2, 0)
    elif OS == "Linux":
        _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+10%" if up else "-10%"])
    elif OS == "Darwin":
        sign = "+" if up else "-"
        _run(["osascript", "-e", f"set volume output volume (output volume of (get volume settings) {sign} 10)"])
    else:
        raise AssistantError("Volume control is not supported here.")
    return "Volume increased." if up else "Volume decreased."


def system_info():
    disk = psutil.disk_usage(os.path.abspath(os.sep))
    info = (f"{OS} {platform.release()}. CPU usage {psutil.cpu_percent(0.5)} percent. "
            f"Memory usage {psutil.virtual_memory().percent} percent. Disk usage {disk.percent} percent.")
    battery = psutil.sensors_battery()
    if battery:
        info += f" Battery {battery.percent:.0f} percent."
    return info


def execute(command, confirm):
    """Run a parsed Command. `confirm(question)` must return True for power actions."""
    intent, entity = command.intent, command.entity
    if intent in APPS:
        return open_app(intent)
    if intent == "open_browser":
        open_url(WEBSITES["google"])
        return "Opening your browser."
    if intent == "website":
        name = ALIASES.get(entity, entity)
        name = name.removeprefix("www.").removesuffix(".com").removesuffix(".org")
        if name not in WEBSITES:
            raise AssistantError(f"{entity} is not on the approved website list.")
        open_url(WEBSITES[name])
        return f"Opening {name}."
    if intent == "search":
        open_url("https://www.google.com/search?q=" + quote_plus(entity))
        return f"Searching for {entity}."
    if intent in ("volume_up", "volume_down"):
        return change_volume(intent == "volume_up")
    if intent in ("shutdown", "restart", "cancel_shutdown"):
        if OS not in POWER:
            raise AssistantError("Power control is not supported on this system.")
        if intent != "cancel_shutdown" and not confirm(f"Really {intent} this computer? Save your work first."):
            return f"{intent.title()} cancelled."
        _run(POWER[OS][intent])
        if intent == "cancel_shutdown":
            return "Scheduled shutdown or restart cancelled."
        return f"{intent.title()} scheduled. Say cancel shutdown to stop it."
    simple = {"time": current_time, "date": current_date, "system_info": system_info, "help": lambda: HELP}
    if intent in simple:
        return simple[intent]()
    raise AssistantError("Sorry, I don't understand that command. Say help for examples.")
