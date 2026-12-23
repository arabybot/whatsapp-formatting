"""The rules alone, without an editor: python3 -m unittest discover tests"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from ..wa_text import check, marks, preview
    from ..wa_text.convert import from_markdown
except ImportError:
    sys.path.insert(0, ROOT)
    from wa_text import check, marks, preview
    from wa_text.convert import from_markdown


def kinds(text):
    return [(s.kind, text[s.inner_start : s.inner_end]) for s in marks.spans(text)]


class Marks(unittest.TestCase):
    def test_each_mark(self):
        self.assertEqual(
            kinds("*b* _i_ ~s~ `c` ```m\nn```"),
            [("bold", "b"), ("italic", "i"), ("strike", "s"), ("code", "c"), ("mono", "m\nn")],
        )

    def test_what_whatsapp_leaves_alone(self):
        for text in ("a*b*", "*b*c", "5*4*3", "* b *", "*b *", "* b*", "**", "*b\nc*", "snake_case_name", "**b**", "~ 5 ~ 6", "مرحبًا*منى*"):
            self.assertEqual(kinds(text), [], text)

    def test_next_to_signs_and_arabic(self):
        self.assertEqual(kinds("(*b*), *c*! و *منى*،"), [("bold", "b"), ("bold", "c"), ("bold", "منى")])

    def test_inside_each_other(self):
        self.assertEqual(marks.plain("*a _b ~c~_* `*d*` _*e*_"), "a b c *d* e")

    def test_addresses_are_not_read(self):
        self.assertEqual(kinds("https://example.com/_a_/*b* and _c_"), [("italic", "c")])

    def test_lines(self):
        text = "> q\n- b\n* c\n12. n\nt\n>no\n```\n- x\n```"
        self.assertEqual([line.kind for line in marks.lines(text)], ["quote", "bullet", "bullet", "number", "text", "text", "text", "text", "text"])


class Convert(unittest.TestCase):
    def same(self, markdown, whatsapp):
        self.assertEqual(from_markdown(markdown), whatsapp)

    def test_inside_a_line(self):
        self.same("**a** __b__ *c* _d_ ***e*** ~~f~~ `g`", "*a* *b* _c_ _d_ *_e_* ~f~ `g`")
        self.same("**a *b* c**", "*a _b_ c*")
        self.same("un**believ**able and 2*3*4", "unbelievable and 2" + "3" + "4")
        self.same("a_b_c `**x**` 5 * 4 * 3", "a_b_c `**x**` 5 * 4 * 3")
        self.same("&lt;b&gt; &amp; caf&eacute;", "<b> & café")

    def test_links(self):
        self.same("[shop](https://example.com/a_b_c?x=*1*)", "shop (https://example.com/a_b_c?x=*1*)")
        self.same("[https://a.com](https://a.com) <https://b.com> [](https://c.com)", "https://a.com https://b.com https://c.com")
        self.same("[mail](mailto:a@example.com) ![a cat](https://a.com/c.png \"Cat\")", "mail (a@example.com) a cat (https://a.com/c.png)")
        self.same("**[shop](https://a.com)**", "*shop (https://a.com)*")

    def test_blocks(self):
        self.same("# One **two**\ntext\n\nThree\n=====\n## Four ##", "*One two*\ntext\n\n*Three*\n*Four*")
        self.same("one\ntwo  \nthree\\\nfour", "one two\nthree\nfour")
        self.same("* a\n+ b\n  more\n    - c\n1) d\n- [ ] e\n- [x] f", "- a\n- b more\n- c\n1. d\n- ☐ e\n- ☑ f")
        self.same("> a\n>b\n>> c", "> a\n> b\n> c")
        self.same("a\n\n\n\nb\n\n***\n", "a\n\nb\n\n———\n")

    def test_code_stays_as_it_is(self):
        self.same("a\n```python\nx = **y**\n\n# no\n```\nb **c**", "a\n\n```x = **y**\n\n# no```\n\nb *c*")
        self.same("~~~\n*x*\n~~~", "```*x*```")

    def test_a_table(self):
        self.same("| A | B |\n|---|:-:|\n| 1 | **2** |\n\nend", "*A* | *B*\n1 | *2*\n\nend")

    def test_a_message_for_whatsapp_stays_readable(self):
        text = "Hello {{1}},\n\n- one\n- two\n\nBye."
        self.same(text, text)

    def test_windows_line_ends(self):
        self.same("# a\r\nb\r\n", "*a*\nb\n")


class Check(unittest.TestCase):
    def one(self, rules, text, marked, words, fixed=None):
        found = rules(text)
        self.assertEqual(len(found), 1, found)
        p = found[0]
        self.assertEqual(text[p.start : p.end], marked)
        self.assertIn(words, p.message)
        if fixed is not None:
            self.assertEqual(p.fix.old, marked)
            self.assertEqual(p.fix.new, fixed)

    def test_messages(self):
        self.assertEqual(check.message("*a* _b_ ~c~ `d` - * e\n* a bullet *b*\n5 * 4 = 20\nhttps://a.com/~x~~ {{1}}"), [])
        self.one(check.message, "a **b** c", "**b**", "one star", "*b*")
        self.one(check.message, "a ~~b~~ c", "~~b~~", "one ~", "~b~")
        self.one(check.message, "a\n## b c", "## b c", "no headings", "*b c*")
        self.one(check.message, "see [b](https://c.com)", "[b](https://c.com)", "as it is written", "b (https://c.com)")
        self.one(check.message, "a *b * c", "*b *", "make this bold", "*b*")
        self.one(check.message, "a _ b_ c", "_ b_", "make this italic", "_b_")
        self.assertEqual(check.message("```a **b** [c](d) * e *``` `**f**`"), [])

    def test_length(self):
        self.assertEqual(check.message("a" * 4096), [])
        self.one(check.message, "a" * 4097, "a", "4096")
        self.assertEqual(check.template("a" * 1024), [])
        self.one(check.template, "a" * 1025, "a", "1024")
        self.one(check.template, "a" * 4097, "a" * 3073, "4097")

    def test_templates(self):
        self.assertEqual(check.template("Hello {{1}}, order {{2}} for {{1}} is ready."), [])
        self.assertEqual(check.template("Hello {{first_name}}, order {{order}} is ready."), [])
        self.one(check.template, "{{1}} is ready.", "{{1}}", "cannot begin")
        self.one(check.template, "Ready: {{1}}\n", "{{1}}", "cannot end")
        self.one(check.template, "Hello {{2}}.", "{{2}}", "{{1}} is missing")
        self.one(check.template, "Hello {{1}} and {{3}}.", "{{3}}", "{{2}} is missing")
        self.one(check.template, "Hello {{ 1 }}.", "{{ 1 }}", "without spaces", "{{1}}")
        self.one(check.template, "Hello {{Name}}.", "{{Name}}", "small letters")
        self.one(check.template, "Hello {{a$}}.", "{{a$}}", "cannot contain")
        self.one(check.template, "Hello {{}}.", "{{}}", "no number and no name")
        self.one(check.template, "Hello {{a}} and {{a}}.", "{{a}}", "twice")
        self.one(check.template, "Hello {{a}} and {{1}}.", "{{a}}", "not both")
        self.one(check.template, "Hello {{1}.", "{{1}", "do not match")
        self.one(check.template, "Hello {1}}.", "{1}}", "do not match")
        self.one(check.template, "Hello {{1.", "{{", "do not match")
        self.assertEqual(check.template("A {brace} alone is fine."), [])


class Preview(unittest.TestCase):
    TEXT = "Hi *Mona* & <all>\n> q ~x~\n- one\n2. two\n\n```a  b\n- c``` end\nhttps://a.com/?x=1&y=2 {{1}}"

    def test_the_sheet(self):
        body = preview.body(self.TEXT)
        self.assertIn("Hi <b>Mona</b> &amp; &lt;all&gt;", body)
        self.assertIn('<div class="quote">q <span class="strike">x</span></div>', body)
        self.assertIn('<div class="item">•&nbsp;one</div>', body)
        self.assertIn('<div class="item">2.&nbsp;two</div>', body)
        self.assertIn('<span class="code">a&nbsp;&nbsp;b<br>-&nbsp;c</span> end', body)
        self.assertIn('<a href="https://a.com/?x=1&amp;y=2">https://a.com/?x=1&amp;y=2</a> <span class="variable">{{1}}</span>', body)
        self.assertEqual(body.count("<div"), 7)

    def test_the_page(self):
        page = preview.page("*مرحبًا*\nHello", "2 characters")
        self.assertIn('<div class="line" dir="auto"><b>مرحبًا</b></div>', page)
        self.assertIn("2 characters", page)

    def test_no_script_gets_through(self):
        for text in ("<script>x</script>", '*"><img src=x>*', "https://a.com/\"><b>", "`<i>`", "{{<b>}}"):
            for out in (preview.sheet(text, ""), preview.page(text, "")):
                self.assertNotRegex(out.split("bubble", 2)[-1], r"<(script|img|i>|b>\s*$)")


class Robust(unittest.TestCase):
    def test_no_cut_makes_it_fall(self):
        text = Preview.TEXT + "\n# a\n| a | b |\n|---|\n~~~\n**\n***a**_~~`\n{{{1}} [a](\n>\n-\n1.\n" + "*_~`" * 5
        for n in range(len(text)):
            for part in (text[:n], text[n:]):
                from_markdown(part)
                check.template(part)
                preview.sheet(part, "")
                marks.plain(part)


if __name__ == "__main__":
    unittest.main()
