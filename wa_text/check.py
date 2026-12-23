"""What a reader would see as stray signs, and what Meta refuses in the body of a template."""
import re
from collections import namedtuple

from .convert import from_markdown
from .marks import BOLD, ITALIC, MARKS, MONO_RE, STRIKE, URL_RE, spans

Fix = namedtuple("Fix", "label start end old new")
Problem = namedtuple("Problem", "start end level message fix")
ERROR, WARNING = "error", "warning"

MESSAGE, BODY = 4096, 1024
VARIABLE = re.compile(r"\{\{(.*?)\}\}")
NAMES = {BOLD: "bold", ITALIC: "italic", STRIKE: "strikethrough"}
# What people bring along from Markdown.
MARKDOWN = [
    (re.compile(r"(?<![*\w])\*\*(?=[^\s*])([^*\n]*[^\s*])\*\*(?![*\w])"), "WhatsApp makes text bold with one star on each side."),
    (re.compile(r"(?<![~\w])~~(?=[^\s~])([^~\n]*[^\s~])~~(?![~\w])"), "WhatsApp strikes text through with one ~ on each side."),
    (re.compile(r"(?m)^#{1,6} (\S.*)$"), "WhatsApp has no headings. Make the line bold."),
    (re.compile(r"\[([^\]\n]+)\]\(([^\s)]+)\)"), "WhatsApp shows this as it is written. Write the address itself."),
]


def _problem(start, end, message, level=ERROR, fix=None):
    return Problem(start, end, level, message, fix)


def _covered(text):
    """Places where nothing is read: monospace, code and web addresses."""
    out = [m.span() for m in MONO_RE.finditer(text)] + [m.span() for m in URL_RE.finditer(text)]
    todo = [(0, len(text))]
    while todo:
        a, b = todo.pop()
        for s in spans(text, a, b):
            if s.kind in ("mono", "code"):
                out.append((s.start, s.end))
            else:
                todo.append((s.inner_start, s.inner_end))
    return out


def message(text):
    """Marks that do not work, and a text that is too long."""
    covered = _covered(text)

    def free(m):
        return not any(a <= m.start() < b for a, b in covered)

    found = []
    for pattern, words in MARKDOWN:
        for m in pattern.finditer(text):
            if free(m):
                fix = Fix("Write it for WhatsApp", m.start(), m.end(), m.group(), from_markdown(m.group()))
                found.append(_problem(m.start(), m.end(), words, WARNING, fix))
    taken = [(p.start, p.end) for p in found]
    for kind, name in NAMES.items():
        mark = re.escape(MARKS[kind])
        for m in re.finditer(r"(?<![\w{0}]){0}([ \t]*)([^\s{0}][^{0}\n]*?)([ \t]*){0}(?![\w{0}])".format(mark), text):
            if (not m[1] and not m[3]) or not free(m) or any(a < m.end() and m.start() < b for a, b in taken):
                continue
            if m.start() == 0 or text[m.start() - 1] == "\n":
                if m[1] and kind == BOLD:  # a bullet
                    continue
            new = MARKS[kind] + m[2] + MARKS[kind]
            fix = Fix("Remove the space", m.start(), m.end(), m.group(), new)
            found.append(_problem(m.start(), m.end(), "There is a space inside the marks, so WhatsApp does not make this %s." % name, WARNING, fix))
    if len(text) > MESSAGE:
        found.append(_problem(MESSAGE, len(text), "A message holds %d characters, this one has %d." % (MESSAGE, len(text))))
    return sorted(found, key=lambda p: (p.start, p.end))


def template(text):
    """The rules for the body of a template, on top of those for a message."""
    found = [p for p in message(text) if p.start != MESSAGE or p.end != len(text)]
    end = len(text.rstrip())
    if end > BODY:
        found.append(_problem(BODY, end, "The body of a template holds %d characters, this one has %d." % (BODY, end)))
    variables = list(VARIABLE.finditer(text))
    numbers, names = [], {}
    for m in variables:
        name = m[1]
        clean = name.strip()
        if name != clean and re.match(r"(\d+|[a-z_]+)$", clean):
            fix = Fix("Remove the spaces", m.start(), m.end(), m.group(), "{{%s}}" % clean)
            found.append(_problem(m.start(), m.end(), "Write the variable without spaces, as {{%s}}." % clean, ERROR, fix))
        if clean.isdigit():
            numbers.append((int(clean), m))
        elif re.match(r"[a-z_]+$", clean):
            if clean in names:
                found.append(_problem(m.start(), m.end(), "The name “%s” is there twice. Each variable needs a name of its own." % clean))
            names[clean] = m
        elif not clean:
            found.append(_problem(m.start(), m.end(), "The variable has no number and no name."))
        elif re.search(r"[#$%]", clean):
            found.append(_problem(m.start(), m.end(), "A variable cannot contain #, $ or %."))
        else:
            found.append(_problem(m.start(), m.end(), "A variable is a number, or a name of small letters and underscores."))
    if numbers and names:
        m = next(iter(names.values()))
        found.append(_problem(m.start(), m.end(), "A template uses numbers or names, not both."))
    elif numbers:
        wanted = 1
        for n, m in sorted(numbers, key=lambda x: x[0]):
            if n == wanted - 1:
                continue
            if n != wanted:
                found.append(_problem(m.start(), m.end(), "The numbers go up one by one from {{1}}, and {{%d}} is missing." % wanted))
                break
            wanted += 1
    rest = VARIABLE.sub(lambda m: " " * len(m.group()), text)
    for m in re.finditer(r"(\{+)[\w ]{0,40}(\}+)|\{{2,}|\}{2,}", rest):
        if not m[1] or len(m[1]) + len(m[2]) > 2:
            found.append(_problem(m.start(), m.end(), "The brackets do not match. A variable has two on each side."))
    body = text.strip()
    if variables and body:
        first, last = variables[0], variables[-1]
        if not text[: first.start()].strip():
            found.append(_problem(first.start(), first.end(), "The body cannot begin with a variable. Put a word before it."))
        if not text[last.end() :].strip():
            found.append(_problem(last.start(), last.end(), "The body cannot end with a variable. Put something after it."))
    return sorted(found, key=lambda p: (p.start, p.end))
