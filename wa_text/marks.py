"""Reads a message the way WhatsApp shows it.

*bold*, _italic_, ~strikethrough~, `code` and ```monospace``` work only when the marks touch the
words inside and no letter or digit touches them from outside, and all but the last on one line.
A line can be a quote (> ), a bullet (- or * ) or a number (1. ).
"""
import re
from collections import namedtuple

Span = namedtuple("Span", "kind start end inner_start inner_end")
Line = namedtuple("Line", "kind label start end")

MONO, CODE, BOLD, ITALIC, STRIKE = "mono", "code", "bold", "italic", "strike"
MARKS = {MONO: "```", CODE: "`", BOLD: "*", ITALIC: "_", STRIKE: "~"}

# No letter or digit on the outside, in any script. The underscore is a mark, not a letter.
_LEFT, _RIGHT = r"(?<![^\W_])", r"(?![^\W_])"
MONO_RE = re.compile(r"```(?!`)(.+?)(?<!`)```", re.S)
INLINE_RE = [(CODE, re.compile(_LEFT + r"(?<!`)`(?!`)([^`\n]+)`(?!`)" + _RIGHT))] + [
    (kind, re.compile(_LEFT + "(?<!{0}){0}(?![{0}\\s])([^{0}\\n]*[^{0}\\s]){0}(?!{0})".format(re.escape(mark)) + _RIGHT))
    for kind, mark in ((BOLD, "*"), (ITALIC, "_"), (STRIKE, "~"))
]
LINE_RE = re.compile(r"(?P<quote>> )|(?P<bullet>[-*] )|(?P<number>\d{1,3}\. )")
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.I)


def spans(text, start=0, end=None):
    """The outermost formatted pieces between start and end, in order. The inside is read again by the caller."""
    end = len(text) if end is None else end
    out, at = [], start
    while at < end:
        best = None
        urls = [m.span() for m in URL_RE.finditer(text, at, end)]
        for kind, pattern in [(MONO, MONO_RE)] + INLINE_RE:
            m = pattern.search(text, at, end)
            while m and any(a < m.start() < b for a, b in urls):
                m = pattern.search(text, m.start() + 1, end)
            if m and (best is None or m.start() < best.start):
                best = Span(kind, m.start(), m.end(), m.start(1), m.end(1))
        if best is None:
            break
        out.append(best)
        at = best.end
    return out


def lines(text):
    """Every line outside monospace blocks, with what it is: quote, bullet, number or text."""
    blocks = [(m.start(), m.end()) for m in MONO_RE.finditer(text)]
    out, at = [], 0
    for raw in text.split("\n"):
        inside = any(a < at < b for a, b in blocks)
        m = None if inside else LINE_RE.match(raw)
        if m:
            out.append(Line(m.lastgroup, m.group().strip(), at + m.end(), at + len(raw)))
        else:
            out.append(Line("text", "", at, at + len(raw)))
        at += len(raw) + 1
    return out


def plain(text, start=0, end=None):
    """What stays when WhatsApp has read the marks."""
    end = len(text) if end is None else end
    out, at = [], start
    for s in spans(text, start, end):
        out.append(text[at : s.start])
        out.append(text[s.inner_start : s.inner_end] if s.kind in (MONO, CODE) else plain(text, s.inner_start, s.inner_end))
        at = s.end
    return "".join(out) + text[at:end]
