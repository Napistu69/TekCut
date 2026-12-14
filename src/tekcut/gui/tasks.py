"""Run blocking work off the UI thread and hand results back via Qt signals."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(object)
    progress = Signal(float)


class Task(QRunnable):
    def __init__(self, fn: Callable, *args, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.signals = _Signals()
        self.setAutoDelete(True)

    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as exc:  # noqa: BLE001
            self.signals.failed.emit(exc)
        else:
            self.signals.done.emit(result)


_keep: set = set()


def run_task(fn: Callable, *args, on_done=None, on_failed=None, **kwargs) -> Task:
    task = Task(fn, *args, **kwargs)
    sig = task.signals
    _keep.add(sig)
    if on_done:
        sig.done.connect(on_done)
    if on_failed:
        sig.failed.connect(on_failed)
    sig.done.connect(lambda *_: _keep.discard(sig))
    sig.failed.connect(lambda *_: _keep.discard(sig))
    QThreadPool.globalInstance().start(task)
    return task


class JobBridge(QObject):
    """Runner callbacks arrive on the worker thread; re-emit them as queued Qt signals."""
    job_changed = Signal(int)
    batch_done = Signal(object)

    def __call__(self, job) -> None:
        self.job_changed.emit(job.id)
