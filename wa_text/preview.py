"""The message as HTML: once for a sheet in the editor, once for a page in the browser."""
import html
import re

from .check import VARIABLE
from .marks import BOLD, CODE, ITALIC, MONO, STRIKE, URL_RE, lines, spans

TAGS = {BOLD: "b", ITALIC: "i"}

STYLE = """
    html { background-color: #efeae2; }
    body { margin: 0; padding: 1.5rem; background-color: #efeae2; color: #111b21; font-family: system; }
    .bubble { background-color: #d9fdd3; border-radius: 8px; padding: 0.6rem 0.9rem; margin-right: 5rem; }
    .quote { background-color: #c6ecc0; border-radius: 4px; padding: 0.1rem 0.6rem; }
    .code { font-family: monospace; background-color: #c6ecc0; }
    .strike { color: #667781; text-decoration: line-through; }
    .variable { color: #0a5c4a; font-weight: bold; }
    a { color: #027eb5; }
    .under { color: #54656f; padding: 0.6rem 0 0 0.9rem; }
"""

PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WhatsApp message</title>
<style>
    body { margin: 0; padding: 32px 20px; background: #efeae2; color: #111b21; font: 16px/1.4 "Segoe UI", "Helvetica Neue", Arial, "Noto Sans Arabic", sans-serif; }
    .bubble { box-sizing: border-box; width: fit-content; max-width: 420px; background: #d9fdd3; border-radius: 8px; padding: 8px 12px; box-shadow: 0 1px 1px rgba(11, 20, 26, .13); overflow-wrap: anywhere; }
    .bubble div { min-height: 1.4em; }
    .quote { border-inline-start: 4px solid #06b27c; background: rgba(0, 0, 0, .05); border-radius: 4px; padding: 0 10px; margin: 2px 0; }
    .code { font-family: Consolas, Menlo, "DejaVu Sans Mono", monospace; font-size: .92em; }
    span.code { background: rgba(0, 0, 0, .06); border-radius: 3px; padding: 0 3px; }
    .item { padding-inline-start: 20px; text-indent: -16px; }
    .strike { text-decoration: line-through; }
    .variable { color: #0a5c4a; font-weight: 600; }
    a { color: #027eb5; }
    .under { max-width: 420px; color: #54656f; font-size: 14px; padding: 10px 12px; }
</style>
</head>
<body>
<div class="bubble">%s</div>
<div class="under">%s</div>
</body>
</html>
"""


def _text(text, page):
    """Text without marks: addresses become links, variables stand out."""
    out, at = [], 0
    for m in re.finditer("%s|%s" % (VARIABLE.pattern, URL_RE.pattern), text, re.I):
        out.append(html.escape(text[at : m.start()], quote=False))
        shown = html.escape(m.group(), quote=False)
        if m.group().startswith("{{"):
            out.append('<span class="variable">%s</span>' % shown)
        else:
            url = m.group() if m.group().lower().startswith("http") else "https://" + m.group()
            out.append('<a href="%s">%s</a>' % (html.escape(url), shown))
        at = m.end()
    out.append(html.escape(text[at:], quote=False))
    joined = "".join(out)
    # The editor joins spaces and has no white-space rule.
    return joined if page else re.sub(" {2,}", lambda m: "&nbsp;" * len(m.group()), joined)


def _inline(text, start, end, page):
    out, at = [], start
    for s in spans(text, start, end):
        out.append(_text(text[at : s.start], page))
        if s.kind in (CODE, MONO):
            code = html.escape(text[s.inner_start : s.inner_end], quote=False)
            out.append('<span class="code">%s</span>' % code.replace(" ", "&nbsp;").replace("\n", "<br>"))
        else:
            inner = _inline(text, s.inner_start, s.inner_end, page)
            out.append('<span class="strike">%s</span>' % inner if s.kind == STRIKE else "<{0}>{1}</{0}>".format(TAGS[s.kind], inner))
        at = s.end
    return "".join(out) + _text(text[at:end], page)


def body(text, page=False):
    text = text.strip("\n")
    direction = ' dir="auto"' if page else ""
    out, skip = [], -1
    for line in lines(text):
        if line.start < skip:
            continue
        end = line.end
        for s in spans(text, line.start):  # monospace may go over several lines
            if s.start >= end:
                break
            if s.kind == MONO and s.end > end:
                end = text.find("\n", s.end)
                end = len(text) if end < 0 else end
        skip = end
        inner = _inline(text, line.start, end, page)
        kind = {"quote": "quote", "bullet": "item", "number": "item"}.get(line.kind, "line")
        label = {"bullet": "•&nbsp;", "number": line.label + "&nbsp;"}.get(line.kind, "")
        out.append('<div class="%s"%s>%s%s</div>' % (kind, direction, label, inner or "&nbsp;"))
    return "\n".join(out)


def sheet(text, under):
    return '<body id="whatsapp-message"><style>%s</style><div class="bubble">%s</div><div class="under">%s</div></body>' % (STYLE, body(text), html.escape(under))


def page(text, under):
    return PAGE % (body(text, page=True), html.escape(under))
