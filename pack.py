"""Makes the ZIP: python3 pack.py"""
import os
import zipfile

from guard import VERSION

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = "safe-edit-guard"
LEFT_OUT = {".git", "dist", ".ruff_cache", "__pycache__", "settings.json", ".gitignore", ".gitattributes"}


def main():
    os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
    target = os.path.join(HERE, "dist", ".ruff_cache", f"{TOP}-{VERSION}.zip")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, below, names in os.walk(HERE):
            below[:] = sorted(d for d in below if d not in LEFT_OUT and not d.endswith(" - safe edits"))
            for name in sorted(set(names) - LEFT_OUT):
                path = os.path.join(folder, name)
                with open(path, "rb") as f:
                    data = f.read()
                place = os.path.relpath(path, HERE).replace(os.sep, "/")
                z.writestr(f"{TOP}/{place}", data)
                if place == "README.md":  # the same text for a double click on Windows
                    z.writestr(f"{TOP}/READ ME FIRST.txt", data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    print(target)


if __name__ == "__main__":
    main()
