"""Optional local AI help through Ollama. Off by default; nothing leaves the computer."""
import json
import os
import urllib.error
import urllib.request

from PyQt6.QtCore import QThread, pyqtSignal

HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if not HOST.startswith("http"):
    HOST = "http://" + HOST
MODEL = os.environ.get("BYTEBELL_MODEL", "llama3.2:3b")


def build_prompt(language, code, error, dutch):
    lang = "Dutch" if dutch else "English"
    return (f"You help a beginner who is learning to program. Reply in {lang}, in at most 6 short sentences, "
            f"in simple words. Explain what the error means and how to fix it. Do not rewrite the whole program.\n\n"
            f"Language: {language}\n\nCode:\n{code[:4000]}\n\nError:\n{error[:2000]}")


def ask(prompt, timeout=120):
    """One blocking call to the local model; raises OSError/ValueError when Ollama is not reachable."""
    data = json.dumps({"model": MODEL, "stream": False, "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(HOST + "/api/chat", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())["message"]["content"].strip()
    except (urllib.error.URLError, KeyError) as e:
        raise OSError(str(e)) from e


class AskThread(QThread):
    answer = pyqtSignal(str)
    failed = pyqtSignal()

    def __init__(self, prompt, parent=None):
        super().__init__(parent)
        self.prompt = prompt

    def run(self):
        try:
            self.answer.emit(ask(self.prompt))
        except (OSError, ValueError):
            self.failed.emit()
