"""The Sphero panel: connect to a BOLT, show its battery, and do a short test roll.

Bluetooth calls block for seconds, so they run one at a time on a worker thread. The page learns
about every change through `on_change` (the server sends the new state to all open pages).
"""
import queue
import threading

from . import config


def default_factory(name):
    from bolt import SpheroBolt          # src/sphero/bolt.py; imports spherov2, so only when used
    return SpheroBolt(toy_name=name)


class SpheroService:
    def __init__(self, log, name=None, factory=default_factory, on_change=None):
        self.log = log
        self.name = name                 # None: the default name in src/sphero/bolt.py
        self.factory = factory
        self.on_change = on_change or (lambda: None)
        self.status = "disconnected"     # disconnected, connecting, connected, rolling, error
        self.battery = None
        self.bolt = None
        self._jobs = queue.Queue()
        threading.Thread(target=self._work, daemon=True).start()

    def to_dict(self):
        return {"name": self.name or "", "status": self.status, "battery": self.battery}

    # ---- called from the server; each queues a job and returns at once ----
    def connect(self, name=None):
        if name:
            self.name = name.strip().upper()
        self._jobs.put(self._connect)

    def disconnect(self):
        self._jobs.put(self._disconnect)

    def test_roll(self):
        self._jobs.put(self._test_roll)

    def wait_idle(self):
        """Block until every queued job has run (tests use this)."""
        self._jobs.join()

    # ---- worker thread ----
    def _work(self):
        while True:
            job = self._jobs.get()
            try:
                job()
            except BaseException as exc:  # SpheroBolt.connect raises SystemExit when it gives up
                self.log.emit(f"Sphero: {exc}", "error")
                self._set("error")
            finally:
                self._jobs.task_done()

    def _set(self, status):
        self.status = status
        self.on_change()

    def _connect(self):
        if self.bolt is not None:
            self.log.emit("Sphero is already connected")
            return
        self._set("connecting")
        self.log.emit(f"Looking for Sphero {self.name or '(default name)'} over Bluetooth…")
        bolt = self.factory(self.name)
        bolt.connect()
        self.bolt = bolt
        self.battery = bolt.battery_percentage()
        self.log.emit(f"Sphero connected (battery {self.battery}%)" if self.battery is not None
                      else "Sphero connected")
        self._set("connected")

    def _disconnect(self):
        if self.bolt is not None:
            self.bolt.disconnect()
            self.bolt = None
            self.log.emit("Sphero disconnected")
        self.battery = None
        self._set("disconnected")

    def _test_roll(self):
        if self.bolt is None:
            self.log.emit("Connect the Sphero first", "warn")
            return
        from spherov2.types import Color
        self._set("rolling")
        self.log.emit("Test roll: forward, then back")
        self.bolt.set_led(Color(0, 0, 255))
        self.bolt.roll(0, config.SPHERO_TEST_SPEED, config.SPHERO_TEST_SECONDS)
        self.bolt.roll(180, config.SPHERO_TEST_SPEED, config.SPHERO_TEST_SECONDS)
        self.bolt.set_led(Color(255, 255, 255))
        self.log.emit("Test roll done. If it didn't move, use a hard, smooth floor.")
        self._set("connected")
