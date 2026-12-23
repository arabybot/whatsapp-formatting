"""Markdown in, WhatsApp out."""
import html
import re

from .marks import BOLD, ITALIC, MARKS, STRIKE

# Stand for the marks while the text is still being read, so that nothing is read twice.
_OPEN = {BOLD: "\ue000", ITALIC: "\ue002", STRIKE: "\ue004"}
_CLOSE = {BOLD: "\ue001", ITALIC: "\ue003", STRIKE: "\ue005"}
_KEPT = "\ue010%d\ue011"

FENCE = re.compile(r"^ {0,3}(```+|~~~+)[^\n`]*\n(.*?)(?:^ {0,3}\1[`~]*[ \t]*$|\Z)", re.S | re.M)
HEADING = re.compile(r" {0,3}#{1,6}[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
RULE = re.compile(r" {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
BULLET = re.compile(r"\s*[-*+][ \t]+(?:\[([ xX])\][ \t]+)?")
NUMBER = re.compile(r"\s*(\d{1,9})[.)][ \t]+")
QUOTE = re.compile(r" {0,3}(?:>[ \t]?)+")
TABLE_LINE = re.compile(r" {0,3}\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
UNDERLINE = re.compile(r" {0,3}(=+|-+)[ \t]*$")


def _inline(text, bold=True):
    kept = []

    def keep(value):
        kept.append(value)
        return _KEPT % (len(kept) - 1)

    def mark(kind):
        return lambda m: _OPEN[kind] + m[1] + _CLOSE[kind]

    text = re.sub(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", lambda m: keep("`" + (m[2].strip() if m[2].strip() else m[2]) + "`"), text)
    text = re.sub(r"\\([!-/:-@\[-`{-~])", lambda m: keep(m[1]), text)
    text = re.sub(r"<((?:https?|mailto|tel):[^>\s]+)>", lambda m: keep(re.sub("^(mailto|tel):", "", m[1])), text)

    def link(m):
        label, url = m[2].strip(), m[3]
        address = re.sub("^(mailto|tel):", "", url)
        return keep(address) if not label or label in (url, address) else label + " (" + keep(address) + ")"

    text = re.sub(r"(!?)\[([^\]]*)\]\(\s*<?([^\s)>]+)>?(?:\s+[\"'(][^)]*)?\)", link, text)
    text = re.sub(r"https?://\S+", lambda m: keep(m[0]), text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"(?<!\*)\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*(?!\*)", lambda m: _OPEN[BOLD] + _OPEN[ITALIC] + m[1] + _CLOSE[ITALIC] + _CLOSE[BOLD], text)
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", mark(BOLD), text)
    text = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", mark(BOLD), text)
    text = re.sub(r"(?<!\d)\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?!\d)", mark(ITALIC), text)  # but not 2*3*4
    text = re.sub(r"(?<!\w)_(?=[^\s_])(.+?)(?<=[^\s_])_(?!\w)", mark(ITALIC), text)
    text = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", mark(STRIKE), text)
    if not bold:
        text = text.replace(_OPEN[BOLD], "").replace(_CLOSE[BOLD], "")
    text = html.unescape(text)
    return re.sub(r"\ue010(\d+)\ue011", lambda m: kept[int(m[1])], text)


def _marks(text):
    """Writes the marks, and leaves out those that WhatsApp would show as they are, inside a word."""
    for kind, mark in ((k, MARKS[k]) for k in _OPEN):
        pattern = re.compile("%s([^%s]*)%s" % (_OPEN[kind], _CLOSE[kind], _CLOSE[kind]))

        def write(m, mark=mark):
            before, after = text[: m.start()].rstrip("\ue000\ue002\ue004"), text[m.end() :].lstrip("\ue001\ue003\ue005")
            glued = before[-1:].isalnum() or after[:1].isalnum()
            return m[1] if glued or "\n" in m[1] else mark + m[1] + mark

        text = pattern.sub(write, text)
    return re.sub("[\ue000-\ue005]", "", text)


def _table(rows):
    cells = [[c.strip() for c in re.split(r"(?<!\\)\|", row.strip().strip("|"))] for row in rows]
    out = [" | ".join(_OPEN[BOLD] + _inline(c, bold=False) + _CLOSE[BOLD] if c else "" for c in cells[0])]
    return out + [" | ".join(_inline(c) for c in row) for row in cells[2:]]


def _paragraphs(text):
    """Lines that belong together. Markdown joins them with a space, WhatsApp would break them."""
    out, part = [], []

    def close():
        if part:
            out.append(_inline(re.sub(r"(?: {2,}|\\)\n", "<br>", "\n".join(part)).replace("\n", " ")))
            del part[:]

    rows = text.split("\n")
    n = 0
    while n < len(rows):
        row = rows[n]
        following = rows[n + 1] if n + 1 < len(rows) else ""
        heading, bullet, number, quote = HEADING.match(row), BULLET.match(row), NUMBER.match(row), QUOTE.match(row)
        if not row.strip():
            close()
            if out and out[-1] != "":
                out.append("")
        elif heading:
            close()
            out.append(_OPEN[BOLD] + _inline(heading[1], bold=False) + _CLOSE[BOLD] if heading[1] else "")
        elif part and UNDERLINE.match(row):
            title = " ".join(x.strip() for x in part)
            del part[:]
            out.append(_OPEN[BOLD] + _inline(title, bold=False) + _CLOSE[BOLD])
        elif "|" in row and TABLE_LINE.match(following) and "-" in following:
            close()
            table = [row]
            while n + 1 < len(rows) and "|" in rows[n + 1]:
                n += 1
                table.append(rows[n])
            out.extend(_table(table))
        elif RULE.match(row):
            close()
            out.append("———")
        elif bullet or number or quote:
            close()
            m = bullet or number or quote
            label = "> " if quote and not (bullet or number) else "- " if bullet else number[1] + ". "
            if bullet and bullet[1]:
                label += "☐ " if bullet[1] == " " else "☑ "
            body = [row[m.end() :].strip()]
            while not quote and n + 1 < len(rows) and re.match(r"\s{2,}\S", rows[n + 1]) and not (BULLET.match(rows[n + 1]) or NUMBER.match(rows[n + 1])):
                n += 1
                body.append(rows[n].strip())
            out.append(label + _inline(" ".join(body)) if any(body) else label.strip())
        else:
            part.append(row.lstrip() if part else row.strip() + ("  " if row.endswith("  ") else ""))
        n += 1
    close()
    return "\n".join(out)


def from_markdown(text):
    out, at = [], 0
    text = text.replace("\r\n", "\n")
    for m in FENCE.finditer(text):
        out.append(_marks(_paragraphs(text[at : m.start()].rstrip("\n"))) + ("\n\n" if text[at : m.start()].strip() else ""))
        out.append("```" + m[2].rstrip("\n") + "```")
        at = m.end()
        out.append("\n\n" if text[at:].strip() else "")
        at += len(text[at:]) - len(text[at:].lstrip("\n"))
    rest = _marks(_paragraphs(text[at:]))
    return ("".join(out) + rest).strip("\n") + ("\n" if text.endswith("\n") else "")
