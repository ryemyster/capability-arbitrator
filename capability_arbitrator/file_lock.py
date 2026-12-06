"""
Purpose: Locks local ledger writes using the operating system's standard library.
Why it exists: Core imports and telemetry should not require a POSIX-only module.
How it works: Uses flock on POSIX and a shared first-byte lock on Windows.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TextIO


@contextmanager
def lock_file(stream: TextIO) -> Iterator[None]:
    """Release the lock even when JSON serialization or a disk write fails."""
    if os.name == "nt":
        import msvcrt

        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
