"""WhatsApp Formatting for Sublime Text. The rules themselves are in the folder wa_text."""
import html
import os
import re
import webbrowser
from urllib.parse import quote

import sublime
import sublime_plugin

from .wa_text import check, preview
from .wa_text.convert import from_markdown
from .wa_text.marks import MARKS

SYNTAX = "WhatsApp Message.sublime-syntax"
LEVELS = {"error": "region.redish", "warning": "region.orangish"}
STATUS = "whatsapp_formatting"

checked = {}  # view id -> (the problems on the screen, "message" or "template")
sheets = {}  # view id -> the preview that follows it


def text_of(view):
    """The selected text, or all of it."""
    parts = [view.substr(r) for r in view.sel() if not r.empty()]
    return "\n".join(parts) if parts else view.substr(sublime.Region(0, view.size()))


def length(text):
    size = len(text.rstrip("\n"))
    return "%d of %d characters%s" % (size, check.MESSAGE, ", and %d for a template" % check.BODY if size <= check.BODY else "")


def later(view, action):
    """Runs the action when the user has stopped typing."""
    count = view.change_count()
    sublime.set_timeout_async(lambda: view.change_count() == count and action(view), 300)


def clear(view):
    checked.pop(view.id(), None)
    for level in LEVELS:
        view.erase_regions("whatsapp_" + level)


def show_problems(view, kind):
    rules = check.template if kind == "template" else check.message
    problems = rules(view.substr(sublime.Region(0, view.size())))
    checked[view.id()] = (problems, kind)
    for level, scope in LEVELS.items():
        mine = [(n, p) for n, p in enumerate(problems) if p.level == level]
        notes = []
        for n, p in mine:
            link = '<a href="%d">%s</a> ' % (n, html.escape(p.fix.label)) if p.fix else ""
            notes.append('<body id="whatsapp-check">%s<span>%s</span></body>' % (link, html.escape(p.message, quote=False)))
        view.add_regions(
            "whatsapp_" + level,
            [sublime.Region(p.start, p.end) for _, p in mine],
            scope,
            "dot",
            sublime.DRAW_NO_FILL | sublime.DRAW_NO_OUTLINE | sublime.DRAW_SQUIGGLY_UNDERLINE,
            annotations=notes,
            annotation_color=view.style_for_scope(scope)["foreground"],
            on_navigate=lambda href: view.run_command("whatsapp_check_fix", {"number": int(href)}),
        )
    return problems


class WhatsappConvertMarkdownCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        regions = [r for r in self.view.sel() if not r.empty()] or [sublime.Region(0, self.view.size())]
        for region in reversed(regions):
            self.view.replace(edit, region, from_markdown(self.view.substr(region)))
        if len(regions) == 1 and regions[0].begin() == 0 and self.view.match_selector(0, "text.plain | text.html.markdown"):
            self.view.assign_syntax(sublime.find_resources(SYNTAX)[0])


class WhatsappMarkCommand(sublime_plugin.TextCommand):
    """Puts the marks around the selection or the word, and takes them away again."""

    def run(self, edit, kind):
        mark = MARKS[kind]
        for region in reversed(list(self.view.sel())):
            region = self.view.word(region) if region.empty() else region
            for part in reversed([region] if kind == "mono" else self.view.split_by_newlines(region)):
                text = self.view.substr(part)
                inner = text.strip()
                if not inner:
                    continue
                around = sublime.Region(part.begin() - len(mark), part.end() + len(mark))
                if self.view.substr(around) == mark + text + mark and part.begin() >= len(mark):
                    self.view.replace(edit, around, text)
                    continue
                done = len(inner) > 2 * len(mark) and inner.startswith(mark) and inner.endswith(mark)
                new = inner[len(mark) : -len(mark)] if done else mark + inner + mark
                # The space goes outside, or WhatsApp would not see the marks.
                self.view.replace(edit, part, text.replace(inner, new, 1))


class WhatsappPreviewCommand(sublime_plugin.TextCommand):
    def run(self, edit, browser=False):
        text = text_of(self.view)
        if browser:
            folder = os.path.join(sublime.cache_path(), "WhatsApp Formatting")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "preview.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(preview.page(text, length(text)))
            webbrowser.open("file://" + quote(path.replace("\\", "/") if path.startswith("/") else "/" + path.replace("\\", "/")))
            return
        window = self.view.window()
        old = sheets.get(self.view.id())
        if old and old.window():
            window.focus_sheet(old)
            return
        contents = preview.sheet(self.view.substr(sublime.Region(0, self.view.size())), length(text))
        sheets[self.view.id()] = window.new_html_sheet("Preview", contents, sublime.ADD_TO_SELECTION | sublime.SEMI_TRANSIENT)
        window.focus_view(self.view)


class WhatsappCheckCommand(sublime_plugin.TextCommand):
    def run(self, edit, kind="message"):
        count = len(show_problems(self.view, kind))
        name = "Template" if kind == "template" else "Message"
        sublime.status_message("%s: %s" % (name, "nothing found" if not count else "1 problem" if count == 1 else "%d problems" % count))


class WhatsappCheckClearCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        clear(self.view)

    def is_enabled(self):
        return self.view.id() in checked


class WhatsappCheckFixCommand(sublime_plugin.TextCommand):
    """Behind the link in an annotation. Changes nothing when the text has moved on."""

    def run(self, edit, number):
        problems, kind = checked.get(self.view.id(), ([], "message"))
        fix = problems[number].fix if number < len(problems) else None
        if fix:
            region = sublime.Region(fix.start, fix.end)
            if self.view.substr(region) == fix.old:
                self.view.replace(edit, region, fix.new)
        show_problems(self.view, kind)

    def is_visible(self):
        return False


class NumberInputHandler(sublime_plugin.TextInputHandler):
    def placeholder(self):
        return "Number with country code, or empty to choose the chat later"

    def validate(self, text):
        return not text.strip() or 7 <= len(re.sub(r"\D", "", text)) <= 15

    def preview(self, text):
        digits = re.sub(r"\D", "", text)
        return "wa.me/" + digits.lstrip("0") if digits else "wa.me"


class WhatsappCopyLinkCommand(sublime_plugin.TextCommand):
    def run(self, edit, number=""):
        text = text_of(self.view).strip("\n")
        digits = re.sub(r"\D", "", number).lstrip("0")
        sublime.set_clipboard("https://wa.me/%s?text=%s" % (digits, quote(text, safe="")))
        sublime.status_message("Copied the link with a message of %d characters" % len(text))

    def input(self, args):
        return None if "number" in args else NumberInputHandler()


class WhatsappListener(sublime_plugin.EventListener):
    def on_modified_async(self, view):
        if view.id() in checked:
            later(view, lambda v: v.id() in checked and show_problems(v, checked[v.id()][1]))
        if view.id() in sheets:
            later(view, self.follow)
        self.count(view)

    def follow(self, view):
        sheet = sheets.get(view.id())
        if sheet and sheet.window():
            text = view.substr(sublime.Region(0, view.size()))
            sheet.set_contents(preview.sheet(text, length(text)))
        else:
            sheets.pop(view.id(), None)

    def count(self, view):
        if view.match_selector(0, "text.whatsapp"):
            view.set_status(STATUS, length(view.substr(sublime.Region(0, view.size()))))
        else:
            view.erase_status(STATUS)

    def on_activated_async(self, view):
        self.count(view)

    def on_close(self, view):
        checked.pop(view.id(), None)
        sheet = sheets.pop(view.id(), None)
        if sheet and sheet.window():
            sheet.close()


def plugin_unloaded():
    for window in sublime.windows():
        for view in window.views():
            clear(view)
            view.erase_status(STATUS)
