"""Every message goes through LogBus.emit and is printed to the terminal and sent to every page."""

from collections import deque
from datetime import datetime

from . import config


class LogBus:
    def __init__(self, history=config.LOG_HISTORY):
        self.history = deque(maxlen=history)
        self.subscribers = []

    def emit(self, text, level="info"):
        """level: info, warn, error or prompt."""
        print(text, flush=True)
        record = {"type": "log", "time": datetime.now().strftime("%H:%M:%S"), "level": level, "text": text}
        self.history.append(record)
        for send in self.subscribers:
            send(record)

    def subscribe(self, send):
        """Replay recent history to `send`, then send it every new record."""
        for record in self.history:
            send(record)
        self.subscribers.append(send)

    def unsubscribe(self, send):
        self.subscribers.remove(send)
