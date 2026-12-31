"""Makes the pictures of the guide from the made-up vault. Linux with a screen and ImageMagick: python3 lab/pictures.py"""
import os
import shutil
import subprocess
import sys
import tempfile
import tkinter

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from guard.window import Window  # noqa: E402


class Person:
    """Chooses these files and says yes."""

    def __init__(self, *choices):
        self.choices = list(choices)

    def folder(self, start):
        return self.choices.pop(0)

    file = folder

    def yes(self, title, text):
        return True

    def tell(self, title, text):
        print(text)


def main():
    folder = tempfile.mkdtemp()
    vault, plan = os.path.join(folder, "Made-up vault"), os.path.join(folder, "plan.json")
    shutil.copytree(os.path.join(HERE, "examples", "Made-up vault"), vault)
    shutil.copy(os.path.join(HERE, "examples", "plan.json"), plan)
    root = tkinter.Tk()
    window = Window(root, os.path.join(folder, "settings.json"), Person(vault, plan))
    root.geometry("1100x600+0+0")
    target = os.path.join(HERE, "docs", "pictures")
    os.makedirs(target, exist_ok=True)

    def picture(name):
        window.vault.configure(text="C:/Users/me/Documents/safe-edit-guard/examples/Made-up vault")
        root.update()
        root.after(300, root.quit)
        root.mainloop()
        size = f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}"
        subprocess.run(["import", "-window", "root", "-crop", size, "+repage", os.path.join(target, name + ".png")], check=True)

    window.buttons["vault"].invoke()
    window.buttons["plan"].invoke()
    picture("1 the plan")
    window._tick("1.2")
    window._tick("5.")
    picture("2 two parts left out")
    with open(os.path.join(vault, "log.md"), "a", encoding="utf-8") as f:
        f.write("- 2026-12-31 Written by hand after the plan was made.\n")
    os.remove(os.path.join(vault, "inbox", "old idea.md"))
    window.desk.open_plan(plan)
    window._show()
    window.list.selection_set("4.")
    root.update()
    picture("3 a note that changed meanwhile")
    window.buttons["apply"].invoke()
    picture("4 applied")
    shutil.rmtree(folder)


if __name__ == "__main__":
    main()
