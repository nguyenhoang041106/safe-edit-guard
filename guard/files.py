"""Puts one file in place, whole or not at all, and never over a save by somebody else.

Half-written files are kept outside the vault, so an interruption leaves nothing in it. On Windows a file that
another program uses cannot be replaced for a moment, so everything here tries again for a while before it gives up.
"""
import contextlib
import errno
import hashlib
import os
import stat
import time

WAITS = (0.05, 0.1, 0.2, 0.4, 0.8)  # seconds between two tries


class Changed(Exception):
    """The file is not what it was expected to be. What was found there is still there."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    """The bytes of a file, or None if there is none."""
    return _patiently(_read, path)


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def _patiently(do, *args):
    for wait in WAITS:
        try:
            return do(*args)
        except PermissionError as e:
            if e.errno != errno.EACCES:
                raise
            time.sleep(wait)
    return do(*args)


def keep_whole(path, data):
    """Writes a file of the guard's own, outside the vault."""
    _patiently(_write, path + ".tmp", data)
    _patiently(os.replace, path + ".tmp", path)


def _write(path, data):
    with open(path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def put(path, new, old, keep, date=None, mode=None, created=None):
    """Makes `new` of `old`. None means that there is no file.

    Looking before writing is not enough, because a save can fall between the look and the replacement. So the
    file that is replaced is held by a second name for a moment, and goes back if a late save landed in it.
    """
    name, end = os.path.splitext(os.path.basename(path))
    ready, held = (os.path.join(keep, f"{word} {time.time_ns()} {name[:50]}{end}.tmp") for word in ("ready", "held"))
    if old is not None and os.path.exists(path) and not os.access(path, os.W_OK):
        raise PermissionError(errno.EPERM, "it is marked as read-only", path)
    try:
        if new is not None:
            _write(ready, new)
            if old is not None:
                mode, created = stat.S_IMODE(os.stat(path).st_mode), made_at(path)
            if mode is not None:
                os.chmod(ready, mode)
            if date is not None:
                os.utime(ready, ns=(date, date))
            if created is not None:
                set_made_at(ready, created)
        if old is None:
            _create(ready, path)
        elif new is None:
            _delete(path, old, held)
        else:
            _replace(ready, path, new, old, held)
    except FileNotFoundError:
        if old is not None and read(path) is None:
            raise Changed from None
        raise
    finally:
        drop(ready)


def _create(ready, path):
    try:
        _patiently(os.link, ready, path)  # unlike a replacement, this fails if a file is there
    except FileExistsError:
        raise Changed from None
    except OSError as e:
        if not _knows_no_links(e):
            raise
        if os.path.lexists(path):
            raise Changed from None
        try:
            _patiently(os.rename, ready, path)  # Windows refuses this too if a file is there
        except FileExistsError:
            raise Changed from None


def _delete(path, old, held):
    def move():
        if _read(path) != old:
            raise Changed
        os.replace(path, held)
    _patiently(move)
    time.sleep(0.03)
    if read(held) != old:
        _create(held, path)  # says Changed if somebody made a new file there meanwhile: then Guard.tidy keeps both
        drop(held)
        raise Changed
    drop(held)


def _replace(ready, path, new, old, held):
    try:
        _patiently(os.link, path, held)
        linked = True
    except OSError as e:
        if not _knows_no_links(e):
            raise
        linked = False  # then a save within the next thousandths of a second would be lost

    def swap():
        if _read(path) != old:
            raise Changed
        os.replace(ready, path)
    try:
        _patiently(swap)
    except BaseException:
        drop(held)  # only a second name of the file in the vault
        raise
    if not linked:
        return
    time.sleep(0.03)
    if read(held) == old:
        drop(held)
    elif read(path) == new:
        _patiently(os.replace, held, path)
        raise Changed


def _knows_no_links(e):
    """Some USB sticks and cloud folders know only one name for a file."""
    return e.errno == errno.EPERM or not isinstance(e, (PermissionError, FileNotFoundError, FileExistsError))


def drop(path):
    """Removes a file of the guard's own. If that is not possible now, Guard.tidy does it the next time."""
    with contextlib.suppress(OSError):
        os.remove(path)


# Windows only: a replaced file would get a new “created” date, and Obsidian shows that date

def made_at(path):
    if os.name != "nt":
        return None
    info = os.stat(path)
    return getattr(info, "st_birthtime_ns", info.st_ctime_ns)


def windows_time(ns):
    """Tenths of a millionth of a second since 1601."""
    return ns // 100 + 116444736000000000


def set_made_at(path, ns):
    """A wrong date is no reason to stop, so every failure is ignored."""
    try:
        import ctypes
        from ctypes import wintypes
        windows = ctypes.WinDLL("kernel32", use_last_error=True)
        windows.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        windows.CreateFileW.restype = wintypes.HANDLE
        windows.SetFileTime.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 3
        windows.CloseHandle.argtypes = [wintypes.HANDLE]
        write_dates, share_all, open_existing = 0x100, 7, 3
        file = windows.CreateFileW(path, write_dates, share_all, None, open_existing, 0, None)
        if file == wintypes.HANDLE(-1).value:
            return
        count = windows_time(ns)
        windows.SetFileTime(file, ctypes.byref(wintypes.FILETIME(count & 0xFFFFFFFF, count >> 32)), None, None)
        windows.CloseHandle(file)
    except (ImportError, AttributeError, OSError, ValueError):
        pass


def too_long(path, windows=os.name == "nt"):
    if windows and len(path) >= 260:
        return "its whole path would be longer than the 260 signs that most Windows programs can open"
    return None
