"""Puts one file in place, whole or not at all, and never over a save by somebody else.

Half-written files are kept outside the vault, so an interruption leaves nothing in it.
"""
import errno
import hashlib
import os
import stat
import time


class Changed(Exception):
    """The file is not what it was expected to be. What was found there is still there."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    """The bytes of a file, or None if there is none."""
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def keep_whole(path, data):
    """Writes a file of the guard's own, outside the vault."""
    _write(path + ".tmp", data)
    os.replace(path + ".tmp", path)


def _write(path, data):
    with open(path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def put(path, new, old, keep, date=None, mode=None):
    """Makes `new` of `old`. None means that there is no file.

    Looking before writing is not enough, because a save can fall between the look and the replacement. So the
    file that is replaced is held by a second name for a moment, and goes back if a late save landed in it.
    """
    ready, held = os.path.join(keep, "ready.tmp"), os.path.join(keep, "held.tmp")
    _remove(ready, held)
    if old is not None and os.path.exists(path) and not os.access(path, os.W_OK):
        raise PermissionError(errno.EACCES, "it is marked as read-only", path)
    try:
        if new is not None:
            _write(ready, new)
            if old is not None:
                mode = stat.S_IMODE(os.stat(path).st_mode)
            if mode is not None:
                os.chmod(ready, mode)
            if date is not None:
                os.utime(ready, ns=(date, date))
        if old is None:
            try:
                os.link(ready, path)  # unlike a replacement, this fails if a file is there
            except FileExistsError:
                raise Changed from None
            return
        if new is None:
            if read(path) != old:
                raise Changed
            os.replace(path, held)
            time.sleep(0.03)
            if read(held) != old:
                _put_back(held, path)
                raise Changed
            return
        os.link(path, held)
        if read(path) != old:
            raise Changed
        os.replace(ready, path)
        time.sleep(0.03)
        if read(held) != old and read(path) == new:
            os.replace(held, path)
            raise Changed
    except FileNotFoundError:
        if old is not None and read(path) is None:
            raise Changed from None
        raise
    finally:
        _remove(ready, held)


def _put_back(held, path):
    try:
        os.link(held, path)
    except FileExistsError:  # somebody made a new file there meanwhile: keep both
        os.replace(held, held.replace("held.tmp", f"rescued {time.time_ns()} {os.path.basename(path)}"))


def _remove(*paths):
    for path in paths:
        if os.path.exists(path):
            os.remove(path)
