"""Runs inside Sublime Text, with the package UnitTesting."""
import unittest

try:
    import sublime
except ImportError:
    raise unittest.SkipTest("needs Sublime Text")
from unittesting import DeferrableTestCase


class Editor(DeferrableTestCase):
    def setUp(self):
        self.window = sublime.active_window()
        self.view = self.window.new_file()
        self.view.set_scratch(True)
        self.view.settings().set("auto_indent", False)

    def tearDown(self):
        self.view.close()

    def write(self, text):
        self.view.run_command("append", {"characters": text})

    def text(self):
        return self.view.substr(sublime.Region(0, self.view.size()))

    def select(self, *parts):
        self.view.sel().clear()
        for part in parts:
            self.view.sel().add(self.view.find(part, 0, sublime.LITERAL))

    def marked(self):
        return [[self.view.substr(r) for r in self.view.get_regions("whatsapp_" + k)] for k in ("error", "warning")]

    def test_convert_a_file(self):
        self.write("# Sale\n\n**20%** off\n")
        self.view.run_command("whatsapp_convert_markdown")
        self.assertEqual(self.text(), "*Sale*\n\n*20%* off\n")
        self.assertTrue(self.view.match_selector(0, "text.whatsapp"))
        self.view.run_command("undo")
        self.assertIn("**20%**", self.text())

    def test_convert_a_selection(self):
        self.write("**a** **b**")
        self.select("**b**")
        self.view.run_command("whatsapp_convert_markdown")
        self.assertEqual(self.text(), "**a** *b*")

    def test_marks_on_and_off(self):
        self.write("one two three")
        self.select("one ", "three")
        self.view.run_command("whatsapp_mark", {"kind": "bold"})
        self.assertEqual(self.text(), "*one* two *three*")
        self.select("one", "*three*")
        self.view.run_command("whatsapp_mark", {"kind": "bold"})
        self.assertEqual(self.text(), "one two three")
        self.view.sel().clear()
        self.view.sel().add(5)
        self.view.run_command("whatsapp_mark", {"kind": "italic"})
        self.assertEqual(self.text(), "one _two_ three")

    def test_marks_each_line_but_monospace_all_of_them(self):
        self.write("a\nb")
        self.view.run_command("select_all")
        self.view.run_command("whatsapp_mark", {"kind": "strike"})
        self.assertEqual(self.text(), "~a~\n~b~")
        self.view.run_command("undo")
        self.view.run_command("select_all")
        self.view.run_command("whatsapp_mark", {"kind": "mono"})
        self.assertEqual(self.text(), "```a\nb```")

    def test_check_repair_and_clear(self):
        self.write("Hello {{2}}, a **sale** today")
        self.view.run_command("whatsapp_check", {"kind": "template"})
        self.assertEqual(self.marked(), [["{{2}}"], ["**sale**"]])
        self.view.run_command("whatsapp_check_fix", {"number": 1})
        self.assertEqual(self.text(), "Hello {{2}}, a *sale* today")
        self.assertEqual(self.marked(), [["{{2}}"], []])
        self.view.run_command("whatsapp_check", {"kind": "message"})
        self.assertEqual(self.marked(), [[], []])
        self.view.run_command("whatsapp_check_clear")

    def test_the_check_follows_the_text(self):
        self.write("Hello {{1}}")
        self.view.run_command("whatsapp_check", {"kind": "template"})
        self.assertEqual(self.marked(), [["{{1}}"], []])
        self.view.sel().clear()
        self.view.sel().add(self.view.size())
        self.view.run_command("insert", {"characters": ", welcome."})
        yield lambda: self.marked() == [[], []]

    def test_copy_as_link(self):
        self.write("*Hi* & welcome\n")
        self.view.run_command("whatsapp_copy_link", {"number": "+20 100 000 0000"})
        yield lambda: sublime.get_clipboard() == "https://wa.me/201000000000?text=%2AHi%2A%20%26%20welcome"
        self.view.run_command("whatsapp_copy_link", {"number": ""})
        yield lambda: sublime.get_clipboard() == "https://wa.me/?text=%2AHi%2A%20%26%20welcome"

    def test_the_preview_opens_once_and_goes_with_the_text(self):
        self.write("*Hi*")
        before = len(self.window.sheets())
        self.view.run_command("whatsapp_preview")
        self.view.run_command("whatsapp_preview")
        self.assertEqual(len(self.window.sheets()), before + 1)
        self.view.close()
        yield lambda: len(self.window.sheets()) == before - 1
        self.view = self.window.new_file()

    def test_the_length_in_the_status_bar(self):
        self.view.assign_syntax("Packages/WhatsApp Formatting/WhatsApp Message.sublime-syntax")
        self.view.sel().clear()
        self.view.sel().add(0)
        self.view.run_command("insert", {"characters": "Hello"})
        yield lambda: self.view.get_status("whatsapp_formatting").startswith("5 of 4096 characters")
