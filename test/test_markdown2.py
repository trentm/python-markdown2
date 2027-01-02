#!/usr/bin/env python
# Copyright (c) 2007-2008 ActiveState Software Inc.
# License: MIT (http://www.opensource.org/licenses/mit-license.php)

"""Test the Python markdown2.py."""

import os
import sys
from os.path import join, dirname, abspath, exists, splitext, basename
import re
from glob import glob
import unittest
import codecs
import difflib
import doctest
from json import loads as json_loads
import warnings

sys.path.insert(0, join(dirname(dirname(abspath(__file__)))))
try:
    import markdown2
finally:
    del sys.path[0]

#---- Test cases

class _MarkdownTestCase(unittest.TestCase):
    """Helper class for Markdown tests."""

    maxDiff = None

    def _assertMarkdownParity(self, text):
        """Assert that markdown2.py produces same output as Markdown.pl."""
        #TODO add normalization
        python_html = markdown2.markdown(text)
        perl_html = _markdown_with_perl(text)

        close_though = ""
        if python_html != perl_html \
           and (python_html.replace('\n', '')
                == perl_html.replace('\n', '')):
            close_though = " (close though -- all but EOLs match)"

        self.assertEqual(python_html, perl_html, _dedent("""\
            markdown2.py didn't produce the same output as Markdown.pl%s:
              ---- text ----
            %s  ---- Python markdown2.py HTML ----
            %s  ---- Perl Markdown.pl HTML ----
            %s""") % (close_though, _display(text),
                      _display(python_html), _display(perl_html)))

    def _assertMarkdownPath(self, text_path, encoding="utf-8", opts=None,
            toc_html_path=None, metadata_path=None):
        with open(text_path, 'r', encoding=encoding) as f:
            text = f.read()
        html_path = splitext(text_path)[0] + ".html"
        with open(html_path, 'r', encoding=encoding) as f:
            html = f.read()
        extra = {}
        if toc_html_path:
            with open(toc_html_path, 'r', encoding=encoding) as f:
                extra["toc_html"] = f.read()
            extra["toc_html_path"] = toc_html_path
        if metadata_path:
            with open(metadata_path, 'r', encoding=encoding) as f:
                extra["metadata"] = json_loads(f.read())
            extra["metadata_path"] = metadata_path
        self._assertMarkdown(text, html, text_path, html_path, opts=opts, **extra)

    def _assertMarkdown(self, text, html, text_path=None, html_path=None,
            opts=None, toc_html=None, toc_html_path=None, metadata=None,
            metadata_path=None):
        """Assert that markdown2.py produces the expected HTML."""
        if text_path is None: text_path = "<text content>"
        if html_path is None: html_path = "<html content>"
        if opts is None:
            opts = {}

        norm_html = norm_html_from_html(html)
        python_html = markdown2.markdown(text, **opts)
        python_norm_html = norm_html_from_html(python_html)

        close_though = ""
        if python_norm_html != norm_html \
           and (python_norm_html.replace('\n', '')
                == norm_html.replace('\n', '')):
            close_though = " (close though -- all but EOLs match)"

        diff = ''
        if python_norm_html != norm_html:
            diff = difflib.unified_diff(
                    norm_html.splitlines(1),
                    python_norm_html.splitlines(1),
                    html_path,
                    "markdown2 "+text_path)
            diff = ''.join(diff)
        errmsg = _dedent("""\
            markdown2.py didn't produce the expected HTML%s:
              ---- text (escaping: .=space, \\n=newline) ----
            %s  ---- Python markdown2.py HTML (escaping: .=space, \\n=newline) ----
            %s  ---- expected HTML (escaping: .=space, \\n=newline) ----
            %s  ---- diff ----
            %s""") % (close_though, _display(text),
                      _display(python_html), _display(html),
                      _indent(diff))

        def charreprreplace(exc):
            if not isinstance(exc, UnicodeEncodeError):
                raise TypeError("don't know how to handle %r" % exc)
            obj_repr = repr(exc.object[exc.start:exc.end])[1:-1]
            return (str(obj_repr), exc.end)
        codecs.register_error("charreprreplace", charreprreplace)

        self.assertEqual(python_norm_html, norm_html, errmsg)

        if toc_html:
            python_toc_html = python_html.toc_html
            python_norm_toc_html = norm_html_from_html(python_toc_html)
            norm_toc_html = norm_html_from_html(toc_html)

            diff = ''
            if python_norm_toc_html != norm_toc_html:
                diff = difflib.unified_diff(
                        norm_toc_html.splitlines(1),
                        python_norm_toc_html.splitlines(1),
                        toc_html_path,
                        "`markdown2 %s`.toc_html" % text_path)
                diff = ''.join(diff)
            errmsg = _dedent("""\
                markdown2.py didn't produce the expected TOC HTML%s:
                  ---- text (escaping: .=space, \\n=newline) ----
                %s  ---- Python markdown2.py TOC HTML (escaping: .=space, \\n=newline) ----
                %s  ---- expected TOC HTML (escaping: .=space, \\n=newline) ----
                %s  ---- diff ----
                %s""") % (close_though, _display(text),
                          _display(python_toc_html), _display(toc_html),
                          _indent(diff))
            self.assertEqual(python_norm_toc_html, norm_toc_html,
                errmsg.encode('utf-8', 'charreprreplace'))

        if metadata:
            self.assertEqual(python_html.metadata, metadata)

    def generate_tests(cls):
        """Add test methods to this class for each test file in
        `cls.cases_dir'.
        """
        cases_pat = join(dirname(__file__), cls.cases_dir, "*.text")
        for text_path in glob(cases_pat):
            # Load an options (`*.opts` file, if any).
            # It must be a Python dictionary. It will be passed as
            # kwargs to the markdown function.
            opts = {}
            opts_path = splitext(text_path)[0] + ".opts"
            if exists(opts_path):
                try:
                    with warnings.catch_warnings(record=True) as caught_warnings:
                        with open(opts_path) as f:
                            opts = eval(f.read())
                    for warning in caught_warnings:
                        print("WARNING: loading %s generated warning: %s - lineno %d" % (opts_path, warning.message, warning.lineno), file=sys.stderr)
                except Exception:
                    _, ex, _ = sys.exc_info()
                    print("WARNING: couldn't load `%s' opts file: %s" \
                          % (opts_path, ex), file=sys.stderr)

            toc_html_path = splitext(text_path)[0] + ".toc_html"
            if not exists(toc_html_path):
                toc_html_path = None
            metadata_path = splitext(text_path)[0] + ".metadata"
            if not exists(metadata_path):
                metadata_path = None

            test_func = lambda self, t=text_path, o=opts, c=toc_html_path, \
                    m=metadata_path: \
                    self._assertMarkdownPath(t, opts=o, toc_html_path=c,
                          metadata_path=m)

            tags_path = splitext(text_path)[0] + ".tags"
            if exists(tags_path):
                tags = []
                with open(tags_path) as f:
                    for line in f:
                        if '#' in line: # allow comments in .tags files
                            line = line[:line.index('#')]
                        tags += line.split()
                test_func.tags = tags

            name = splitext(basename(text_path))[0]
            name = name.replace(' - ', '_')
            name = name.replace(' ', '_')
            name = re.sub("[(),]", "", name)
            test_name = "test_%s" % name
            setattr(cls, test_name, test_func)
    generate_tests = classmethod(generate_tests)

class TMTestCase(_MarkdownTestCase):
    cases_dir = "tm-cases"

class MarkdownTestTestCase(_MarkdownTestCase):
    """Test cases from MarkdownTest-1.0."""
    cases_dir = "markdowntest-cases"

class PHPMarkdownTestCase(_MarkdownTestCase):
    """Test cases from MDTest."""
    cases_dir = "php-markdown-cases"

class PHPMarkdownExtraTestCase(_MarkdownTestCase):
    """Test cases from MDTest.

    These are all knownfailures because these test non-standard Markdown
    syntax no implemented in markdown2.py.  See
    <http://www.michelf.com/projects/php-markdown/extra/> for details.
    """
    cases_dir = "php-markdown-extra-cases"


class DirectTestCase(_MarkdownTestCase):
    """These are specific test that I found were broken in
    Python-markdown (markdown.py).
    """

    def test_header_ids_from_file_vars(self):
        md = markdown2.Markdown(use_file_vars=True)
        modeline = "<!-- -*- markdown-extras: header-ids{} -*- -->\n"
        for option, heading_id in (
            ("", "heading"), ("=chapter", "chapter-heading")
        ):
            html = md.convert(modeline.format(option) + "# Heading\n")
            self.assertIn('<h1 id="{}">Heading</h1>'.format(heading_id), html)
            self.assertEqual(md.convert("# Heading\n"), "<h1>Heading</h1>\n")

    def test_toc_from_file_vars(self):
        md = markdown2.Markdown(use_file_vars=True)
        for option in ("toc", "header-ids, toc"):
            with self.subTest(option=option):
                modeline = "<!-- -*- markdown-extras: %s -*- -->\n" % option
                html = md.convert(modeline + "# Heading\n")
                self.assertIn('<h1 id="heading">Heading</h1>', html)
                self.assertIn('<a href="#heading">Heading</a>', html.toc_html)
                plain_html = md.convert("# Heading\n")
                self.assertEqual(plain_html, "<h1>Heading</h1>\n")

    def test_footnote_numbers_reset_between_conversions(self):
        md = markdown2.Markdown(extras=["footnotes"])
        md.convert("First[^first], second[^second].\n\n"
                   "[^first]: First note.\n[^second]: Second note.")
        html = md.convert("Second[^second].\n\n[^second]: Second note.")
        self.assertIn('<a href="#fn-second">1</a>', html)
        self.assertIn('<li id="fn-second">', html)

    def test_many_distinct_code_spans(self):
        source = '\n\n'.join('`value_%s`' % i for i in range(1000))
        expected = '\n\n'.join('<p><code>value_%s</code></p>' % i for i in range(1000)) + '\n'
        self.assertEqual(markdown2.markdown(source), expected)

    def test_many_links_with_backslash_escapes(self):
        link = 'Paragraph %s has [a link](https://example.com/%s).'
        html = ('<p>Paragraph %s has '
                '<a href="https://example.com/%s">a link</a>.</p>')
        escaped = r'An \*escaped\* star and a C:\dir path.'
        source = '\n\n'.join([link % (i, i) for i in range(1000)] + [escaped])
        expected = '\n\n'.join(
            [html % (i, i) for i in range(1000)]
            + [r'<p>An *escaped* star and a C:\dir path.</p>']) + '\n'
        self.assertEqual(markdown2.markdown(source), expected)

    def test_unescape_nested_tokens(self):
        md = markdown2.Markdown()
        md.reset()
        inner = r'\1\g<0>\\ *'
        middle = '<code>%s</code>' % markdown2._hash_text(inner)
        outer = '<div>%s</div>' % markdown2._hash_text(middle)
        for entries in ([(inner, markdown2._hash_text(inner)),
                         (middle, markdown2._hash_text(middle))],
                        [(middle, markdown2._hash_text(middle)),
                         (inner, markdown2._hash_text(inner))]):
            md._code_table = dict(entries)
            md.html_blocks = {markdown2._hash_text(outer): outer}
            self.assertEqual(md._unescape_special_chars(markdown2._hash_text(outer)),
                             '<div><code>%s</code></div>' % inner)

    def test_unescape_special_chars_inside_html(self):
        md = markdown2.Markdown()
        md.reset()
        html = '<div>%s %s</div>' % (md._escape_table['*'], md._escape_table['\\'])
        token = markdown2._hash_text(html)
        md.html_blocks[token] = html
        self.assertEqual(md._unescape_special_chars(token), '<div>* \\</div>')

    def test_unescape_leaves_unknown_tokens_and_plain_text(self):
        md = markdown2.Markdown()
        md.reset()
        text = 'plain \\ text <div>md5-%s</div>' % ('0' * 32)
        self.assertEqual(md._unescape_special_chars(text), text)

    def test_unescape_repeated_tokens(self):
        md = markdown2.Markdown()
        md.reset()
        value = r'\g<0> * literal'
        token = markdown2._hash_text(value)
        md._code_table[value] = token
        self.assertEqual(md._unescape_special_chars('%s %s' % (token, token)), '%s %s' % (value, value))

    def test_unescape_duplicate_token_priority(self):
        md = markdown2.Markdown()
        md.reset()
        token = md._escape_table['*']
        md._code_table['code value'] = token
        md.html_blocks[token] = '<div>HTML value</div>'
        self.assertEqual(md._unescape_special_chars(token), '*')

    def test_slow_hr(self):
        import time
        text = """\
* * *

This on *almost* looks like an hr, except for the trailing '+'. In older
versions of markdown2.py this was pathologically slow:

- - - - - - - - - - - - - - - - - - - - - - - - - +
"""
        html = """\
<hr />

<p>This on <em>almost</em> looks like an hr, except for the trailing '+'. In older
versions of markdown2.py this was pathologically slow:</p>

<p>- - - - - - - - - - - - - - - - - - - - - - - - - +</p>
"""
        start = time.time()
        self._assertMarkdown(text, html)
        end = time.time()
        delta = end - start
        self.assertTrue(delta < 1.0, "It took more than 1s to process "
            "'slow-hr'. It took %.2fs. Too slow!" % delta)
    test_slow_hr.tags = ["perf"]

    def test_code_in_strong(self):
        self._assertMarkdown(
            '**look at `this code` call**',
            '<p><strong>look at <code>this code</code> call</strong></p>\n')
    test_code_in_strong.tags = ["code", "strong"]

    def test_starter_pre(self):
        self._assertMarkdown(
            _indent('#!/usr/bin/python\nprint "hi"'),
            '<pre><code>#!/usr/bin/python\nprint "hi"\n</code></pre>\n')
    test_starter_pre.tags = ["pre", "recipes"]

    def test_pre(self):
        self._assertMarkdown(_dedent('''\
            some starter text

                #!/usr/bin/python
                print "hi"'''),
            '<p>some starter text</p>\n\n<pre><code>#!/usr/bin/python\nprint "hi"\n</code></pre>\n')

    def test_russian(self):
        ko = '\\u043b\\u0449' # 'ko' on russian keyboard
        self._assertMarkdown("## %s" % ko,
            '<h2>%s</h2>\n' % ko)
    test_russian.tags = ["unicode", "issue3"]

    def test_head_and_style_block_tags(self):
        # `head` and `style` are block-level, but were missing from the
        # liberal block-tag list, so a single-line `<style>...</style>` (or
        # `<head>`) got wrapped in a spurious `<p>`.
        self._assertMarkdown(
            '<style>body { margin-left: 1.25cm; }</style>',
            '<style>body { margin-left: 1.25cm; }</style>\n')
        self._assertMarkdown(
            '<head><meta charset="UTF-8"></head>',
            '<head><meta charset="UTF-8"></head>\n')
    test_head_and_style_block_tags.tags = ["html", "issue331"]

    def test_breaks_and_break_on_newline_together(self):
        # `break-on-newline` is an alias for the breaks extra; supplying both
        # in the common list form used to raise TypeError during setup.
        expected = '<p>a<br />\nb</p>\n'
        self.assertEqual(
            markdown2.markdown('a\nb', extras=['breaks', 'break-on-newline']),
            expected)
        self.assertEqual(
            markdown2.markdown('a\nb', extras=['break-on-newline', 'breaks']),
            expected)
        # Each alone keeps its documented behaviour.
        self.assertEqual(
            markdown2.markdown('a\nb', extras=['break-on-newline']), expected)
        self.assertEqual(
            markdown2.markdown('a\nb', extras=['breaks']), '<p>a\nb</p>\n')
        # A breaks dict with other options is preserved, not overwritten.
        self.assertEqual(
            markdown2.markdown(
                'a\\\nb',
                extras={'breaks': {'on_backslash': True},
                        'break-on-newline': None}),
            '<p>a<br />\nb</p>\n')
    test_breaks_and_break_on_newline_together.tags = ["breaks", "extras"]
    
    def test_metadata_no_blank_line(self):
        # A single-block document with no blank line (e.g. a tab-indented code
        # block) gives the metadata extra nothing to split on, so re.split
        # returns a single element. This used to raise IndexError; it should
        # render normally with no metadata extracted.
        result = markdown2.markdown('\tsome indented code', extras=['metadata'])
        self.assertEqual(result, '<pre><code>some indented code\n</code></pre>\n')
        self.assertEqual(result.metadata, {})
    test_metadata_no_blank_line.tags = ["metadata", "issue"]

    def test_metadata_leading_hr_no_closing_fence(self):
        # A document that opens with '---' (a horizontal rule) but has no
        # closing '---' fence is not front matter. This used to raise
        # IndexError; it should render the '---' as an <hr>.
        result = markdown2.markdown('---\n# My Document\n', extras=['metadata'])
        self.assertEqual(result, '<hr />\n\n<h1>My Document</h1>\n')
        self.assertEqual(result.metadata, {})
    test_metadata_leading_hr_no_closing_fence.tags = ["metadata", "issue"]

    def test_metadata_fenced_front_matter_still_parsed(self):
        # A complete '---' fenced front-matter block is still extracted.
        result = markdown2.markdown('---\ntitle: Hi\n---\n# Body\n',
                                    extras=['metadata'])
        self.assertEqual(result.metadata, {'title': 'Hi'})
        self.assertEqual(result, '<h1>Body</h1>\n')
    test_metadata_fenced_front_matter_still_parsed.tags = ["metadata"]

    def test_metadata_still_parsed_without_fence(self):
        # The fix must not change how leading key: value metadata is parsed.
        result = markdown2.markdown('title: Hello\nauthor: Me\n\n# Body\n',
                                    extras=['metadata'])
        self.assertEqual(result.metadata, {'title': 'Hello', 'author': 'Me'})
        self.assertEqual(result, '<h1>Body</h1>\n')
    test_metadata_still_parsed_without_fence.tags = ["metadata"]

    def test_toc_with_persistent_object(self):
        """
        Tests that the toc is the same every time it's run on HTML, even if the Markdown object isn't disposed of.
        """
        md = markdown2.Markdown(extras=["toc"])
        html = """
# Header 1
## Header 1.1
## Header 1.2
### Header 1.3
# Header 2
## Header 2.1
        """
        expected_toc_html = """<ul>
  <li><a href="#header-1">Header 1</a>
  <ul>
    <li><a href="#header-11">Header 1.1</a></li>
    <li><a href="#header-12">Header 1.2</a>
    <ul>
      <li><a href="#header-13">Header 1.3</a></li>
    </ul></li>
  </ul></li>
  <li><a href="#header-2">Header 2</a>
  <ul>
    <li><a href="#header-21">Header 2.1</a></li>
  </ul></li>
</ul>
"""
        self.assertEqual(expected_toc_html, md.convert(html).toc_html)
        # Do it again, to check if the toc_html is just appended rather than replaced
        self.assertEqual(expected_toc_html, md.convert(html).toc_html)
        # Create different html, and confirm toc_html is replaced
        html = """
# I'm new html
## I don't have to be long, just different
"""
        expected_toc_html = """<ul>
  <li><a href="#im-new-html">I'm new html</a>
  <ul>
    <li><a href="#i-dont-have-to-be-long-just-different">I don't have to be long, just different</a></li>
  </ul></li>
</ul>
"""
        self.assertEqual(expected_toc_html, md.convert(html).toc_html)
    test_toc_with_persistent_object.tags = ["toc", "issue208"]

    def test_reused_instance_escapes_like_fresh_one(self):
        md = markdown2.Markdown()
        md.convert("[a link](https://example.com/page)")
        text = r"Type \https://example.com/page to see it."
        self.assertEqual(md.convert(text), markdown2.Markdown().convert(text))
    test_reused_instance_escapes_like_fresh_one.tags = ["issue763"]

    def test_reused_instance_code_spans_like_fresh_one(self):
        md = markdown2.Markdown()
        md.convert("`first_code_span`")
        text = "plain `second_code_span` text"
        self.assertEqual(md.convert(text), markdown2.Markdown().convert(text))
    test_reused_instance_code_spans_like_fresh_one.tags = ["issue763"]

    def test_reused_instance_tables_do_not_grow(self):
        # Stale entries made each convert() slower than the last on a
        # long-lived instance. Compare table sizes rather than timings.
        doc = "[link{0}](https://example.com/{0}) `code{0}`\n"
        md = markdown2.Markdown()
        md.convert(doc.format(0))
        sizes = (len(md._escape_table), len(md._code_table))
        for i in range(1, 50):
            md.convert(doc.format(i))
        self.assertEqual((len(md._escape_table), len(md._code_table)), sizes)
    test_reused_instance_tables_do_not_grow.tags = ["issue763"]

    def test_unclosed_inline_links_linear_time(self):
        import time

        cases = [
            ("[a](" * 4000, "<p>%s</p>\n" % ("[a](" * 4000)),
            ("![a](" * 4000, "<p>%s</p>\n" % ("![a](" * 4000)),
            ("[a](<" * 4000, "<p>%s</p>\n" % ("[a](&lt;" * 4000)),
            ("[a](<" * 4000 + ")", '<p><a href="%s">a</a></p>\n' % ("&lt;" + "[a](&lt;" * 3999)),
            ("[a](" * 4000 + ") ", '<p>%s<a href="">a</a> </p>\n' % ("[a](" * 3999)),
            (
                ("[a](" + "[x](y) ") * 2000,
                '<p>%s</p>\n' % ('[a](<a href="y">x</a> ' * 2000),
            ),
            (
                "<http://example.com> " + "[a](" * 4000,
                '<p><a href="http://example.com">http://example.com</a> %s</p>\n'
                % ("[a](" * 4000),
            ),
            (
                ("[" + "[a](" * 500 + "](x) ") * 20 + '")',
                '<p>%s")</p>\n' % (('<a href="x">%s</a> ' % ("[a](" * 500)) * 20),
            ),
        ]
        for text, expected in cases:
            t0 = time.monotonic()
            actual = markdown2.markdown(text)
            elapsed = time.monotonic() - t0
            self.assertEqual(actual, expected)
            self.assertLess(
                elapsed, 1.0, "Too slow (%.3fs) for unclosed inline links" % elapsed
            )
        # Ensure autolinks in the unedited suffix still protect brackets
        # opened inside an earlier resolved anchor under safe_mode="escape".
        safe_text = "[foo <a title='!['>bar](http://o) <http://example.com/x](http://bad)>"
        self.assertEqual(
            markdown2.markdown(safe_text, safe_mode="escape"),
            '<p><a href="http://o">foo &lt;a title=\'![\'&gt;bar</a> '
            '<a href="http://example.com/x](http://bad)">http://example.com/x](http://bad)</a></p>\n',
        )
    test_unclosed_inline_links_linear_time.tags = ["perf", "issue750"]


class DocTestsTestCase(unittest.TestCase):
    def test_api(self):
        test = doctest.DocFileTest("api.doctests")
        test.runTest()


#---- internal support stuff

_xml_escape_re = re.compile(r'&#(x[0-9A-Fa-f]{2,3}|[0-9]{2,3});')
def _xml_escape_sub(match):
    escape = match.group(1)
    if escape[0] == 'x':
        return chr(int('0'+escape, base=16))
    else:
        return chr(int(escape))

_markdown_email_link_re = re.compile(r'<a href="(.*?&#.*?)">(.*?)</a>', re.U)
def _markdown_email_link_sub(match):
    href, text = match.groups()
    href = _xml_escape_re.sub(_xml_escape_sub, href)
    text = _xml_escape_re.sub(_xml_escape_sub, text)
    return '<a href="{}">{}</a>'.format(href, text)

def norm_html_from_html(html):
    """Normalize (somewhat) Markdown'd HTML.

    Part of Markdown'ing involves obfuscating email links with
    randomize encoding. Undo that obfuscation.

    Also normalize EOLs.
    """
    if not isinstance(html, str):
        html = html.decode('utf-8')
    html = _markdown_email_link_re.sub(
        _markdown_email_link_sub, html)
    html = html.replace('\r\n', '\n')
    return html


def _display(s):
    """Markup the given string for useful display."""
    if not isinstance(s, str):
        s = s.decode("utf-8")
    s = _indent(_escaped_text_from_text(s, "whitespace"), 4)
    if not s.endswith('\n'):
        s += '\n'
    return s

def _markdown_with_perl(text):
    markdown_pl = join(dirname(__file__), "Markdown.pl")
    if not exists(markdown_pl):
        raise OSError("`%s' does not exist: get it from "
                      "http://daringfireball.net/projects/markdown/"
                      % markdown_pl)

    i, o = os.popen2("perl %s" % markdown_pl)
    i.write(text)
    i.close()
    html = o.read()
    o.close()
    return html


# Recipe: dedent (0.1.2)
def _dedentlines(lines, tabsize=8, skip_first_line=False):
    """_dedentlines(lines, tabsize=8, skip_first_line=False) -> dedented lines

        "lines" is a list of lines to dedent.
        "tabsize" is the tab width to use for indent width calculations.
        "skip_first_line" is a boolean indicating if the first line should
            be skipped for calculating the indent width and for dedenting.
            This is sometimes useful for docstrings and similar.

    Same as dedent() except operates on a sequence of lines. Note: the
    lines list is modified **in-place**.
    """
    DEBUG = False
    if DEBUG:
        print("dedent: dedent(..., tabsize=%d, skip_first_line=%r)"\
              % (tabsize, skip_first_line))
    indents = []
    margin = None
    for i, line in enumerate(lines):
        if i == 0 and skip_first_line: continue
        indent = 0
        for ch in line:
            if ch == ' ':
                indent += 1
            elif ch == '\t':
                indent += tabsize - (indent % tabsize)
            elif ch in '\r\n':
                continue # skip all-whitespace lines
            else:
                break
        else:
            continue # skip all-whitespace lines
        if DEBUG: print("dedent: indent=%d: %r" % (indent, line))
        if margin is None:
            margin = indent
        else:
            margin = min(margin, indent)
    if DEBUG: print("dedent: margin=%r" % margin)

    if margin is not None and margin > 0:
        for i, line in enumerate(lines):
            if i == 0 and skip_first_line: continue
            removed = 0
            for j, ch in enumerate(line):
                if ch == ' ':
                    removed += 1
                elif ch == '\t':
                    removed += tabsize - (removed % tabsize)
                elif ch in '\r\n':
                    if DEBUG: print("dedent: %r: EOL -> strip up to EOL" % line)
                    lines[i] = lines[i][j:]
                    break
                else:
                    raise ValueError("unexpected non-whitespace char %r in "
                                     "line %r while removing %d-space margin"
                                     % (ch, line, margin))
                if DEBUG:
                    print("dedent: %r: %r -> removed %d/%d"\
                          % (line, ch, removed, margin))
                if removed == margin:
                    lines[i] = lines[i][j+1:]
                    break
                elif removed > margin:
                    lines[i] = ' '*(removed-margin) + lines[i][j+1:]
                    break
            else:
                if removed:
                    lines[i] = lines[i][removed:]
    return lines

def _dedent(text, tabsize=8, skip_first_line=False):
    """_dedent(text, tabsize=8, skip_first_line=False) -> dedented text

        "text" is the text to dedent.
        "tabsize" is the tab width to use for indent width calculations.
        "skip_first_line" is a boolean indicating if the first line should
            be skipped for calculating the indent width and for dedenting.
            This is sometimes useful for docstrings and similar.

    textwrap.dedent(s), but don't expand tabs to spaces
    """
    lines = text.splitlines(1)
    _dedentlines(lines, tabsize=tabsize, skip_first_line=skip_first_line)
    return ''.join(lines)

# Recipe: indent (0.2.1)
def _indent(s, width=4, skip_first_line=False):
    """_indent(s, [width=4]) -> 's' indented by 'width' spaces

    The optional "skip_first_line" argument is a boolean (default False)
    indicating if the first line should NOT be indented.
    """
    lines = s.splitlines(1)
    indentstr = ' '*width
    if skip_first_line:
        return indentstr.join(lines)
    else:
        return indentstr + indentstr.join(lines)


# Recipe: text_escape (0.1)
def _escaped_text_from_text(text, escapes="eol"):
    r"""Return escaped version of text.

        "escapes" is either a mapping of chars in the source text to
            replacement text for each such char or one of a set of
            strings identifying a particular escape style:
                eol
                    replace EOL chars with '\r' and '\n', maintain the actual
                    EOLs though too
                whitespace
                    replace EOL chars as above, tabs with '\t' and spaces
                    with periods ('.')
                eol-one-line
                    replace EOL chars with '\r' and '\n'
                whitespace-one-line
                    replace EOL chars as above, tabs with '\t' and spaces
                    with periods ('.')
    """
    #TODO:
    # - Add 'c-string' style.
    # - Add _escaped_html_from_text() with a similar call sig.
    import re

    if isinstance(escapes, str):
        if escapes == "eol":
            escapes = {'\r\n': "\\r\\n\r\n", '\n': "\\n\n", '\r': "\\r\r"}
        elif escapes == "whitespace":
            escapes = {'\r\n': "\\r\\n\r\n", '\n': "\\n\n", '\r': "\\r\r",
                       '\t': "\\t", ' ': "."}
        elif escapes == "eol-one-line":
            escapes = {'\n': "\\n", '\r': "\\r"}
        elif escapes == "whitespace-one-line":
            escapes = {'\n': "\\n", '\r': "\\r", '\t': "\\t", ' ': '.'}
        else:
            raise ValueError("unknown text escape style: %r" % escapes)

    # Sort longer replacements first to allow, e.g. '\r\n' to beat '\r' and
    # '\n'.
    escapes_keys = list(escapes.keys())
    escapes_keys.sort(key=lambda a: len(a), reverse=True)
    def repl(match):
        val = escapes[match.group(0)]
        return val
    escaped = re.sub("(%s)" % '|'.join([re.escape(k) for k in escapes_keys]),
                     repl,
                     text)

    return escaped

def _one_line_summary_from_text(text, length=78,
        escapes={'\n':"\\n", '\r':"\\r", '\t':"\\t"}):
    r"""Summarize the given text with one line of the given length.

        "text" is the text to summarize
        "length" (default 78) is the max length for the summary
        "escapes" is a mapping of chars in the source text to
            replacement text for each such char. By default '\r', '\n'
            and '\t' are escaped with their '\'-escaped repr.
    """
    if len(text) > length:
        head = text[:length-3]
    else:
        head = text
    escaped = _escaped_text_from_text(head, escapes)
    if len(text) > length:
        summary = escaped[:length-3] + "..."
    else:
        summary = escaped
    return summary


#---- hook for testlib

def test_cases():
    """This is called by test.py to build up the test cases."""
    TMTestCase.generate_tests()
    yield TMTestCase
    MarkdownTestTestCase.generate_tests()
    yield MarkdownTestTestCase
    PHPMarkdownTestCase.generate_tests()
    yield PHPMarkdownTestCase
    PHPMarkdownExtraTestCase.generate_tests()
    yield PHPMarkdownExtraTestCase
    yield DirectTestCase
    yield DocTestsTestCase
