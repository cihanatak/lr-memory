"""One opening of the transcript for one background reading (refute.py).

The reader searches the session's record up to CALLS times, and each search is a process of its own that would open the
file. Where a virus scanner reads a file through when it is opened after a write, that is what the reading waits for: on
the author's PC a 139 MB transcript took 107 to 123 seconds to open and under 5 to search. So the hook that starts the
reader opens the file once and hands out its bytes, over a local pipe or socket, to the searches of this reading, which
know the address and a key from their environment. Nothing stays behind when the reading ends. A search that gets no answer
opens the file itself.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import threading
import time
import uuid
from pathlib import Path

VAR = "COL_RECORD"  # address, key and file, for the processes a reading starts
SHARE = "COL_EVIDENCE_SHARE"  # a file: what this reading has been given so far, a line for each command
# all a reader has seen is read again with each command. Asked for 14 at most, readers ran up to 22 with long rows, and
# two of the author's first 42 live readings took 23% of the tokens
CALLS, CHARS = 14, 80_000
SPENT = "Your share of the record is used up. Run no more commands; answer from what you have."
CHUNK = 4 << 20  # bytes of one answer
HELLO, PATIENCE = 3, 60  # seconds for each word of the greeting, and for an answer


def _open(path: Path):
    """Open for reading; on Windows without keeping Claude Code from moving or deleting the file."""
    if os.name != "nt":
        return open(path, "rb", buffering=0)
    import _winapi
    import msvcrt
    h = _winapi.CreateFile(str(path), _winapi.GENERIC_READ, 7, _winapi.NULL, _winapi.OPEN_EXISTING, 0, _winapi.NULL)
    return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY), "rb", buffering=0)


def _name(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


class _Brief:
    """A connection whose words must come in time; the greeting of multiprocessing waits without end."""

    def __init__(self, conn):
        self.send_bytes, self._conn = conn.send_bytes, conn

    def recv_bytes(self, most: int | None = None) -> bytes:
        if not self._conn.poll(HELLO):
            raise EOFError("no greeting")
        return self._conn.recv_bytes(most)


class _Served:
    def __init__(self, path: Path):
        from multiprocessing.connection import Listener
        self.file, self.lock, self.over, self.key = _open(path), threading.Lock(), threading.Event(), os.urandom(32)
        try:
            self.listener = Listener(family="AF_PIPE" if os.name == "nt" else "AF_UNIX")
        except BaseException:
            self.file.close()
            raise
        self.ears = threading.Thread(target=self._listen, daemon=True)
        self.ears.start()

    def _listen(self) -> None:
        with contextlib.suppress(Exception):
            while not self.over.is_set():
                try:
                    conn = self.listener.accept()
                except (OSError, EOFError):  # a caller that left at once
                    time.sleep(0.05)
                    continue
                threading.Thread(target=self._answer, args=(conn,), daemon=True).start()

    def _answer(self, conn) -> None:
        from multiprocessing import AuthenticationError
        from multiprocessing.connection import answer_challenge, deliver_challenge
        with conn, contextlib.suppress(EOFError, OSError, ValueError, AuthenticationError):
            deliver_challenge(_Brief(conn), self.key)
            answer_challenge(_Brief(conn), self.key)
            while True:
                at, n = (int(x) for x in conn.recv_bytes(100).split())
                with self.lock:
                    got = self.file.read(min(n, CHUNK)) if self.file.seek(at) == at else b""
                conn.send_bytes(got)

    def close(self) -> None:
        from multiprocessing.connection import Client
        self.over.set()
        with contextlib.suppress(OSError, EOFError):
            if self.ears.is_alive():
                Client(self.listener.address).close()  # wakes the listener
        self.ears.join(2)
        with contextlib.suppress(OSError):
            self.listener.close()
        with self.lock:
            self.file.close()


@contextlib.contextmanager
def served(path: Path):
    """While this lasts, opened(path) here and in the processes started here reads through this one opening."""
    try:
        s = _Served(path)
    except (OSError, ValueError):  # no pipe or socket to be had: everybody opens the file, as without it
        yield
        return
    before = os.environ.get(VAR)
    os.environ[VAR] = json.dumps([s.listener.address, s.key.hex(), _name(path)])
    try:
        yield
    finally:
        if before is None:
            os.environ.pop(VAR, None)
        else:
            os.environ[VAR] = before
        s.close()


class _Remote(io.RawIOBase):
    """The transcript as a file whose bytes come from the hook; from the file itself once the hook does not answer."""

    def __init__(self, path: Path, conn):
        self._path, self._conn, self._file, self._at = path, conn, None, 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._at

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence not in (0, 1):
            raise io.UnsupportedOperation("a transcript that grows has no fixed end")
        self._at = max(0, offset + (self._at if whence else 0))
        return self._at

    def readinto(self, buffer) -> int:
        got = None
        if self._file is None:
            try:
                self._conn.send_bytes(b"%d %d" % (self._at, min(len(buffer), CHUNK)))
                if self._conn.poll(PATIENCE):
                    got = self._conn.recv_bytes()
            except (OSError, EOFError):
                pass
            if got is None:
                self._file = open(self._path, "rb", buffering=0)
        if got is None:
            self._file.seek(self._at)
            got = self._file.read(len(buffer))
        buffer[:len(got)] = got
        self._at += len(got)
        return len(got)

    def close(self) -> None:
        if not self.closed:
            self._conn.close()
            if self._file is not None:
                self._file.close()
        super().close()


def opened(path: Path):
    """The transcript, opened for reading: through the reading's one opening where there is one."""
    from multiprocessing import AuthenticationError
    from multiprocessing.connection import Client, answer_challenge, deliver_challenge
    conn = None
    try:
        address, key, name = json.loads(os.environ.get(VAR) or "[]")
        if name == _name(path):
            conn = Client(address)
            answer_challenge(_Brief(conn), bytes.fromhex(key))
            deliver_challenge(_Brief(conn), bytes.fromhex(key))
            return io.BufferedReader(_Remote(Path(path), conn), 1 << 20)
    except (OSError, EOFError, ValueError, TypeError, AuthenticationError):
        if conn is not None:
            conn.close()
    return open(path, "rb")


def share_left() -> int | None:
    """How many characters this reading may still be given; None when no file is named for it: then there is no limit."""
    try:
        with open(os.environ[SHARE], encoding="ascii") as f:
            given = [int(x) for x in f.read().split()]
    except (KeyError, OSError, ValueError):
        return None
    return max(0, CHARS - sum(given)) if len(given) < CALLS else 0


def used(share: Path) -> int:
    """How many commands a reading has run."""
    try:
        return len(share.read_text(encoding="ascii").split())
    except (OSError, ValueError):
        return 0


def share_take(n: int) -> None:
    with contextlib.suppress(KeyError, OSError):
        with open(os.environ[SHARE], "r+", encoding="ascii") as f:  # a search that outlives its reading makes no new file
            f.seek(0, os.SEEK_END)
            f.write(f"{n}\n")


@contextlib.contextmanager
def share(folder: Path):
    """The file one reading's share is counted in. A clean-up that fails costs nobody the reading."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("share-*.txt"):  # of a hook that was ended
        with contextlib.suppress(OSError):
            if time.time() - old.stat().st_mtime > 86400:
                old.unlink()
    f = folder / f"share-{uuid.uuid4().hex}.txt"
    f.write_text("", encoding="ascii")
    try:
        yield f
    finally:
        with contextlib.suppress(OSError):
            f.unlink()
