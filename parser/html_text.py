"""HTML -> clean text for the LLM (stdlib html.parser, no BeautifulSoup).

Drops non-content parts of the page (head, script, style, nav, header, footer),
turns block tags into line breaks and list items into "- ".
"""

import re
from html import unescape
from html.parser import HTMLParser

SKIP_TAGS = {"head", "script", "style", "noscript", "nav", "header", "footer", "svg", "button", "input"}
BLOCK_TAGS = {"p", "div", "section", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "main"}
VOID_TAGS = {"br", "input", "img", "meta", "link", "hr"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIP_TAGS and tag not in VOID_TAGS:
            self.skip_depth += 1
        elif self.skip_depth == 0 and tag in BLOCK_TAGS:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and tag not in VOID_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
        elif self.skip_depth == 0 and tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip_depth == 0:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    text = "".join(parser.parts)
    lines = [re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in text.split("\n")]
    out: list[str] = []
    for line in lines:
        if line in ("", "-"):
            continue
        out.append(line)
    return "\n".join(out)


_ITEMPROP_TITLE = re.compile(r"""<(\w+)[^>]*\bitemprop=["']title["'][^>]*>(.*?)</\1>""", re.DOTALL | re.IGNORECASE)
_H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.DOTALL | re.IGNORECASE)
# Branded Profesia templates put a menu heading into <h1> as well.
_MENU_HEADING = re.compile(r"(?:open positions|careers?|kari[eé]ra|pracovn[eé] pr[ií]le[zž]itosti|about us)\b", re.IGNORECASE)


def page_title(html: str) -> str | None:
    """Job title from the markup; None if the page has no usable heading (then the LLM's title is used)."""
    candidates = [m.group(2) for m in _ITEMPROP_TITLE.finditer(html)] + [m.group(1) for m in _H1.finditer(html)]
    for raw in candidates:
        title = " ".join(unescape(re.sub(r"<[^>]+>", " ", raw)).split())
        if title and not _MENU_HEADING.match(title):
            return title
    return None
