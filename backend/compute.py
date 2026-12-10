from contextlib import contextmanager
import fcntl
from pathlib import Path

from .extensions import db


class ComputeBusy(RuntimeError):
    pass


@contextmanager
def compute_slot():
    """Reserve CPU model work across local server and training processes."""
    database = db.engine.url.database
    lock = Path(database).with_suffix(".compute.lock")
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ComputeBusy("Another inspection or local training job is running") from error
        # The training subprocess inherits this open file description.
        yield handle
