"""Output a terminale e notifiche (multipiattaforma)."""
import platform
import shutil
import subprocess
import sys
from datetime import datetime


def _ts():
    return datetime.now().strftime("%H:%M:%S")


def ok(msg):
    print(f"  [{_ts()}] ✅ {msg}", flush=True)


def info(msg):
    print(f"  [{_ts()}] ℹ️  {msg}", flush=True)


def warn(msg):
    print(f"  [{_ts()}] ⚠️  {msg}", flush=True)


def phase(n, total, label):
    print(f"\n[{n}/{total}] {label}...", flush=True)


def progress(msg):
    print(f"\r  ⏳ {msg}    ", end="", flush=True)


def notify(title, message):
    """Notifica desktop best-effort: macOS, Linux; su Windows solo il beep."""
    try:
        system = platform.system()
        if system == "Darwin":
            script = f'display notification "{message}" with title "{title}" sound name "Glass"'
            subprocess.run(["osascript", "-e", script], check=False, capture_output=True)
        elif system == "Linux" and shutil.which("notify-send"):
            subprocess.run(["notify-send", title, message], check=False, capture_output=True)
        else:
            sys.stdout.write("\a")
    except Exception:
        pass
