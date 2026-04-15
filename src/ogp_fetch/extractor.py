"""HTML → raw meta dict.

Pure function: feed HTML, get a dict with every ``og:*``, ``twitter:*``,
``<title>``, ``<meta name="description">``, ``<link rel="canonical">``,
and ``<link rel="icon">`` we found. No precedence, no URL resolution —
that's the normalizer's job. We stop reading once ``</head>`` appears.

We use stdlib ``html.parser.HTMLParser`` with ``convert_charrefs=True``,
which means ``&amp;``, ``&#39;``, and friends are already decoded by the
time we see the text.
"""

from __future__ import annotations

from html.parser import HTMLParser


class _HeadExtractor(HTMLParser):
    """Collect metadata tags from the ``<head>`` of an HTML document.

    ``raw`` is a flat dict. Open Graph and Twitter keys keep their full
    prefixed name (``og:title``, ``twitter:card``). Plain HTML features
    get synthesised keys (``__title__``, ``__description__``,
    ``__canonical__``, ``__favicon__``).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.raw: dict[str, str] = {}
        self._in_title = False
        self._title_buf: list[str] = []
        self._stopped = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._stopped:
            return
        a = {k.lower(): (v or "") for k, v in attrs}

        if tag == "meta":
            # Open Graph / app-specific: <meta property="og:title" content="...">
            key = a.get("property") or a.get("name")
            content = a.get("content", "")
            if not key or not content:
                return
            key = key.strip().lower()
            # First writer wins — real pages sometimes repeat tags.
            if key.startswith("og:") or key.startswith("twitter:") or key in {
                "description",
                "author",
                "keywords",
            }:
                target = key if ":" in key else f"__{key}__"
                self.raw.setdefault(target, content)
            return

        if tag == "link":
            rel = a.get("rel", "").lower().strip()
            href = a.get("href", "")
            if not href:
                return
            # rel can be space-separated: "shortcut icon", "apple-touch-icon icon"
            rels = set(rel.split())
            if "canonical" in rels:
                self.raw.setdefault("__canonical__", href)
            if "icon" in rels or "shortcut" in rels:
                self.raw.setdefault("__favicon__", href)
            return

        if tag == "title":
            self._in_title = True
            return

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            if self._title_buf:
                self.raw.setdefault("__title__", "".join(self._title_buf).strip())
            self._in_title = False
        elif tag == "head":
            # Everything we care about lives in <head>; stop parsing cheaply.
            self._stopped = True

    def handle_data(self, data: str) -> None:
        if self._in_title and not self._stopped:
            self._title_buf.append(data)


def extract(html: str) -> dict[str, str]:
    """Parse HTML and return a raw metadata dict.

    Empty or malformed HTML yields an empty dict — never raises.
    """
    if not html:
        return {}
    parser = _HeadExtractor()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        # Malformed HTML shouldn't crash the CLI. Return whatever we got.
        pass
    return dict(parser.raw)
