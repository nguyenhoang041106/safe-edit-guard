"""Remembers the last vault, so that nobody has to choose it each time."""
import json

from . import files


def remembered(settings):
    try:
        last = json.loads(files.read(settings) or b"{}").get("vault", "")
        return last if isinstance(last, str) else ""
    except (ValueError, AttributeError, OSError):
        return ""


def remember(settings, vault):
    try:
        files.keep_whole(settings, json.dumps({"vault": vault}, ensure_ascii=False).encode("utf-8"))
    except OSError:
        pass  # then it asks again next time
