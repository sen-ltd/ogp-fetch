"""Raw meta dict → :class:`OgpData` with precedence + URL resolution.

Precedence rules (first wins):

    title:       og:title       → twitter:title       → <title>
    description: og:description → twitter:description → <meta name="description">
    image:       og:image       → twitter:image       → (none)

Relative URLs in ``og:image``, ``twitter:image``, ``og:url``, the
canonical link, and the favicon are resolved to absolute URLs using
``urllib.parse.urljoin`` against the ``base_url`` (normally the URL we
fetched from). If we couldn't fetch (``--no-resolve``), we leave
relatives as-is.

Pure function. No I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urljoin


@dataclass(frozen=True)
class TwitterCard:
    card: Optional[str] = None
    site: Optional[str] = None
    creator: Optional[str] = None


@dataclass(frozen=True)
class OgpData:
    """Normalized link-preview metadata.

    ``url`` is the requested URL (or ``None`` if we parsed from stdin
    without a base). Every other field may be ``None`` if the page
    didn't expose it.
    """

    url: Optional[str]
    title: Optional[str] = None
    description: Optional[str] = None
    image: Optional[str] = None
    image_alt: Optional[str] = None
    site_name: Optional[str] = None
    type: Optional[str] = None
    locale: Optional[str] = None
    twitter: TwitterCard = field(default_factory=TwitterCard)
    canonical: Optional[str] = None
    favicon: Optional[str] = None

    def is_empty(self) -> bool:
        """True when no meaningful metadata was found.

        We ignore ``url`` because that was supplied by the caller, not
        extracted from the page. If title/description/image are all
        missing, the page had nothing worth previewing.
        """
        return not (self.title or self.description or self.image)

    def to_dict(self) -> dict[str, object]:
        return {
            "url": self.url,
            "title": self.title,
            "description": self.description,
            "image": self.image,
            "image_alt": self.image_alt,
            "site_name": self.site_name,
            "type": self.type,
            "locale": self.locale,
            "twitter": {
                "card": self.twitter.card,
                "site": self.twitter.site,
                "creator": self.twitter.creator,
            },
            "canonical": self.canonical,
            "favicon": self.favicon,
        }


def _pick(raw: dict[str, str], *keys: str) -> Optional[str]:
    """Return the first non-empty value among ``keys``."""
    for k in keys:
        v = raw.get(k)
        if v:
            v = v.strip()
            if v:
                return v
    return None


def _resolve(base: Optional[str], value: Optional[str]) -> Optional[str]:
    """Resolve ``value`` against ``base`` if both are set.

    If ``base`` is ``None`` (``--no-resolve`` stdin mode) we pass the
    value through untouched. ``urljoin`` already does the right thing
    for absolute URLs (``https://...``), protocol-relative (``//cdn``),
    root-relative (``/static/x.png``), and same-directory (``x.png``).
    """
    if value is None:
        return None
    if base is None:
        return value
    try:
        return urljoin(base, value)
    except Exception:
        return value


def normalize(raw: dict[str, str], base_url: Optional[str]) -> OgpData:
    """Apply precedence rules and URL resolution to a raw meta dict."""

    title = _pick(raw, "og:title", "twitter:title", "__title__")
    description = _pick(
        raw, "og:description", "twitter:description", "__description__"
    )
    image = _pick(raw, "og:image", "og:image:url", "twitter:image", "twitter:image:src")
    image_alt = _pick(raw, "og:image:alt", "twitter:image:alt")
    site_name = _pick(raw, "og:site_name", "application-name")
    og_type = _pick(raw, "og:type")
    locale = _pick(raw, "og:locale")

    twitter = TwitterCard(
        card=_pick(raw, "twitter:card"),
        site=_pick(raw, "twitter:site"),
        creator=_pick(raw, "twitter:creator"),
    )

    canonical = _pick(raw, "__canonical__", "og:url")
    favicon = _pick(raw, "__favicon__")
    canonical_url = _resolve(base_url, canonical)

    return OgpData(
        url=base_url,
        title=title,
        description=description,
        image=_resolve(base_url, image),
        image_alt=image_alt,
        site_name=site_name,
        type=og_type,
        locale=locale,
        twitter=twitter,
        canonical=canonical_url,
        favicon=_resolve(base_url, favicon),
    )
