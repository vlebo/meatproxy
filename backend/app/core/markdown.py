import re

import nh3
from markdown_it import MarkdownIt

# html=False: raw HTML in input is escaped, never rendered. Images disabled (tracking/abuse).
_md = MarkdownIt("commonmark", {"html": False, "linkify": False, "breaks": True}).disable(["image"])

_ALLOWED_TAGS = {
    "p",
    "br",
    "strong",
    "em",
    "code",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "li",
    "a",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "del",
}


def render(text: str) -> str:
    html = _md.render(text)
    return nh3.clean(
        html,
        tags=_ALLOWED_TAGS,
        attributes={"a": {"href"}, "code": {"class"}},
        url_schemes={"http", "https", "mailto"},
        link_rel="nofollow ugc noopener noreferrer",
    )


# Any-case http(s):// and scheme-relative //host.tld (not // in a path, nor a code comment like //TODO).
_URLISH = re.compile(r"(?i)https?://|(?<![\w/:.])//[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}")


# Rendered anchors that leave the site: any scheme (browsers resolve "http:evil.com" to http://evil.com/) or //host.
# Internal links are always /meatspace/... or #r-1.
_OFFSITE_A = re.compile(r'<a href="(?:[a-z][a-z0-9+.-]*:|//)', re.IGNORECASE)


def count_links(text: str) -> int:
    """Links a post carries: what markdown turns into <a>, or URL-looking text in plain-text fields."""
    return max(len(_URLISH.findall(text)), len(_OFFSITE_A.findall(render(text))))
