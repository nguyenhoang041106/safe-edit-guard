"""The window itself, on a real screen or a virtual one. Left out where there is none."""
import json
import os
import unittest

from .helpers import THREE, VaultTest

try:
    import tkinter
    tkinter.Tk().destroy()
    from guard.window import Window
    WHY_NOT = ""
except (ImportError, RuntimeError) as e:
    WHY_NOT = str(e)
except Exception as e:  # tkinter is there, but no screen
    if "display" not in str(e):
        raise
    WHY_NOT = str(e)


class Person:
    """Stands in for the person at the small windows that ask something."""

    def __init__(self):
        self.answers, self.asked, self.told = [], [], []

    def folder(self, start):
        return self.answers.pop(0)

    file = folder

    def yes(self, title, text):
        self.asked.append(text)
        answer = self.answers.pop(0)
        return answer() if callable(answer) else answer

    def tell(self, title, text):
        self.told.append(text)


@unittest.skipIf(WHY_NOT, WHY_NOT)
class WindowTest(VaultTest):
    def setUp(self):
        super().setUp()
        self.file = os.path.join(self.folder, "plan.json")
        self.save(*THREE)
        self.settings = os.path.join(self.folder, "settings.json")
        self.start()

    def save(self, *notes):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"format": "edit-plan", "version": 1, "title": "Three notes", "notes": notes}, f)

    def start(self):
        root = tkinter.Tk()
        self.addCleanup(root.destroy)
        self.person = Person()
        self.window = Window(root, self.settings, self.person)
        root.update()

    def press(self, name):
        self.window.buttons[name].invoke()
        self.window.root.update()

    def open(self):
        self.person.answers += [self.vault, self.file]
        self.press("vault")
        self.press("plan")

    def text(self):
        return self.window.text.get("1.0", "end")

    def usable(self, name):
        return not self.window.buttons[name].instate(["disabled"])

    def test_from_start_to_undo(self):
        before = self.state()
        self.assertFalse(self.usable("plan") or self.usable("apply") or self.usable("undo"))
        self.open()
        self.assertEqual(self.state(), before)
        self.assertIn("- second", self.text())
        self.assertEqual(len(self.window.list.get_children()), 3)
        self.person.answers.append(True)
        self.press("apply")
        self.assertIn("2 notes change, 1 is new", self.person.asked[-1])
        self.assertIn("- second", self.read("log.md"))
        self.assertIn("Applied", self.text())
        self.assertFalse(self.usable("apply"))
        self.person.answers.append(True)
        self.press("undo")
        self.assertEqual(self.state(), before)
        self.assertFalse(self.usable("undo"))

    def test_it_says_that_it_is_at_work(self):
        self.open()
        seen, do = [], self.window.desk.apply
        self.window.desk.apply = lambda: seen.append((self.window.sum.cget("text"), self.window.root.cget("cursor"))) or do()
        self.person.answers.append(True)
        self.press("apply")
        self.assertEqual(seen, [("Applying…", "watch")])
        self.assertEqual(self.window.root.cget("cursor"), "")

    def test_no_changes_nothing(self):
        self.open()
        before = self.state()
        self.person.answers.append(False)
        self.press("apply")
        self.assertEqual(self.state(), before)
        self.assertTrue(self.usable("apply"))

    def click(self, at, where="image"):
        item = self.window.item(at)
        self.window.list.see(item)
        self.window.root.update()
        x, y, wide, high = self.window.list.bbox(item)
        for x in range(x, x + wide, 2):
            if where in self.window.list.identify_element(x, y + high // 2):
                break
        else:
            self.fail("no tick box found")
        self.window.list.event_generate("<Button-1>", x=x + 2, y=y + high // 2)
        self.window.list.event_generate("<ButtonRelease-1>", x=x + 2, y=y + high // 2)
        self.window.root.update()

    def test_a_click_on_the_box_leaves_a_note_out(self):
        self.open()
        self.click((1, None))
        self.assertNotIn("- second", self.text())
        self.person.answers.append(True)
        self.press("apply")
        self.assertIn("Left out: 1", self.person.asked[-1])
        self.assertNotIn("- second", self.read("log.md"))
        self.assertTrue(os.path.exists(self.at("wiki/new/Mới.md")))

    def test_a_click_on_the_name_only_shows_the_note(self):
        self.open()
        self.click((3, None), "text")
        self.assertEqual(self.window.list.selection(), (self.window.item((3, None)),))
        self.assertIn("- second", self.text())

    def test_the_space_bar_does_the_same_as_a_click_on_the_box(self):
        self.open()
        self.window.list.focus_force()
        self.window.list.selection_set(self.window.item((1, None)))
        self.window.list.focus(self.window.item((1, None)))
        self.window.list.event_generate("<space>")
        self.window.root.update()
        self.assertNotIn("- second", self.text())
        self.assertEqual(self.window.list.selection(), (self.window.item((1, None)),))

    def test_the_changes_of_a_note_are_seen_at_once_and_a_closed_note_stays_closed(self):
        self.save({"note": "log.md", "action": "edit", "changes": [{"at_end": "- a"}, {"find": "first", "replace": "1st"}]}, THREE[1])
        self.open()
        note = self.window.item((1, None))
        self.assertTrue(self.window.list.item(note, "open"))
        self.window.list.item(note, open=False)
        self.click((2, None))
        self.assertFalse(self.window.list.item(note, "open"))

    def test_a_tick_does_not_lose_the_place_in_the_text(self):
        self.save({"note": "a.md", "action": "create", "text": "line\n" * 300}, *THREE)
        self.open()
        self.window.text.yview_moveto(0.5)
        self.window.root.update()
        before = self.window.text.index("@0,0")
        self.click((4, None))
        self.assertEqual(self.window.text.index("@0,0"), before)

    def test_nothing_ticked_means_nothing_to_apply(self):
        self.save(THREE[0])
        self.open()
        self.click((1, None))
        self.assertFalse(self.usable("apply"))
        self.assertIn("Nothing is ticked", self.text())

    def test_what_does_not_fit_is_told(self):
        self.write("wiki/new/Mới.md", "by hand")
        self.open()
        self.assertIn("already a note with this name", self.text())
        self.assertTrue(self.usable("apply"))

    def test_a_note_that_changes_while_the_question_is_open(self):
        self.open()

        def save_and_say_yes():
            self.write("log.md", "# Log\r\n- first\r\n- by hand\r\n")
            return True
        self.person.answers.append(save_and_say_yes)
        self.press("apply")
        self.assertNotIn("second", self.read("log.md"))
        self.assertIn("by hand", self.text())
        self.assertIn("changed", self.person.told[-1])
        self.person.answers.append(True)
        self.press("apply")
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- by hand\r\n- second\r\n")

    def test_undo_asks_before_it_leaves_notes_out(self):
        self.open()
        self.person.answers.append(True)
        self.press("apply")
        self.write("wiki/new/Mới.md", "by hand")
        self.person.answers += [True, False]
        self.press("undo")
        self.assertIn("second", self.read("log.md"))
        self.assertIn("Mới.md", self.person.asked[-1])
        self.person.answers += [True, True]
        self.press("undo")
        self.assertNotIn("second", self.read("log.md"))
        self.assertEqual(self.read("wiki/new/Mới.md"), "by hand")

    def test_a_long_message_is_cut_so_that_its_buttons_stay_on_the_screen(self):
        self.save(*({"note": f"new/{n}.md", "action": "create", "text": "x"} for n in range(60)))
        self.open()
        self.person.answers.append(True)
        self.press("apply")
        for n in range(60):
            self.write(f"new/{n}.md", "by hand")
        self.person.answers += [True, False]
        self.press("undo")
        self.assertLess(self.person.asked[-1].count("\n"), 25)
        self.assertIn("more", self.person.asked[-1])

    def test_undo_takes_back_the_set_it_asked_about(self):
        self.open()
        self.person.answers.append(True)
        self.press("apply")

        def another_set():
            self.apply({"note": "index.md", "action": "edit", "changes": [{"at_end": "other"}]})
            return True
        self.person.answers.append(another_set)
        self.press("undo")
        self.assertIn("other", self.read("index.md"))
        self.assertNotIn("second", self.read("log.md"))

    def test_the_vault_is_remembered(self):
        self.open()
        self.start()
        self.assertIn("Não thử", self.window.vault.cget("text"))
        self.assertTrue(self.usable("plan"))

    def test_a_vault_that_is_gone_is_not_a_problem(self):
        with open(self.settings, "w") as f:
            json.dump({"vault": self.folder + "/gone"}, f)
        self.start()
        self.assertFalse(self.usable("plan"))
        self.assertEqual(self.person.told, [])

    def test_a_file_that_is_no_plan(self):
        with open(self.file, "w") as f:
            f.write("hello")
        self.open()
        self.assertIn("not a plan", self.person.told[-1])
        self.assertFalse(self.usable("apply"))

    def test_closing_the_question_for_a_file_does_nothing(self):
        self.person.answers += ["", self.vault, ""]
        self.press("vault")
        self.press("vault")
        self.press("plan")
        self.assertEqual(self.person.told, [])

    def test_the_history(self):
        self.open()
        self.person.answers.append(True)
        self.press("apply")
        self.press("history")
        self.assertIn("0001", self.text())
        self.assertIn("Three notes", self.text())

    def test_an_interrupted_set_is_told_at_the_start(self):
        self.open()
        self.person.answers.append(True)
        self.press("apply")
        record = os.path.join(self.guard.keep, "sets", "0001", "set.json")
        with open(record, encoding="utf-8") as f:
            data = json.load(f)
        with open(record, "w", encoding="utf-8") as f:
            json.dump({**data, "state": "applying"}, f)
        self.start()
        self.assertIn("interrupted", self.text())
        self.assertTrue(self.usable("undo"))

    def test_a_damaged_record_is_told_and_does_not_keep_the_window_closed(self):
        self.open()
        self.person.answers.append(True)
        self.press("apply")
        with open(os.path.join(self.guard.keep, "sets", "0001", "set.json"), "wb") as f:
            f.write(bytes(40))
        self.start()
        self.assertIn("damaged", self.text())
        self.assertFalse(self.usable("undo") or self.usable("history"))

    def test_an_unexpected_mistake_is_told_and_not_hidden(self):
        self.window.root.after(0, lambda: 1 / 0)
        self.window.root.update()
        self.assertIn("division", self.person.told[-1])


if __name__ == "__main__":
    unittest.main()
