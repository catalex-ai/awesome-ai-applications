"""Private JSON files shared by the agents' tools, the website and the CLI."""
import contextlib
import fcntl
import json
import os
from pathlib import Path


def home():
    return Path(os.environ.get("APPOINTMENTS_HOME") or Path.home() / ".appointments")


def data_dir():
    path = home() / "data"
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def read(path, default):
    """The file's JSON, or default when there is no file. A damaged file is an
    error: treating it as empty would lose bookings."""
    try:
        return json.loads(Path(path).read_text(encoding="utf8"))
    except FileNotFoundError:
        return default


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf8") as handle:
        json.dump(value, handle, indent=1, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


@contextlib.contextmanager
def lock(path):
    """One writer at a time, across processes."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)
