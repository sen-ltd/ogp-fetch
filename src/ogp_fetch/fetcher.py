"""HTTP fetch with timeout + size cap.

We wrap ``httpx`` sync client so tests can inject
``httpx.MockTransport``. The caller passes a configured client (or we
build a default one); this module just streams the response, capping
the total bytes we'll buffer so a hostile server can't exhaust memory
by serving a 5 GB HTML file.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import httpx

from ogp_fetch import __version__

DEFAULT_USER_AGENT = f"ogp-fetch/{__version__} (+https://github.com/sen-ltd/ogp-fetch)"
DEFAULT_MAX_SIZE = 2 * 1024 * 1024  # 2 MB
DEFAULT_TIMEOUT = 10.0


class FetchError(Exception):
    """Any failure talking to the origin, parsing included."""


@dataclass(frozen=True)
class FetchResult:
    """What we got back for a successful fetch."""

    url: str  # The final URL after redirects.
    html: str
    content_type: str


def build_client(
    *,
    timeout: float = DEFAULT_TIMEOUT,
    user_agent: str = DEFAULT_USER_AGENT,
    transport: Optional[httpx.BaseTransport] = None,
) -> httpx.Client:
    """Construct an httpx client with OGP-friendly defaults.

    Many sites serve different HTML to the default ``python-httpx``
    User-Agent — either a bot page or a 403. A UA that looks like a
    real tool + accepts HTML is the minimum bar.
    """
    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "en,*;q=0.5",
    }
    return httpx.Client(
        headers=headers,
        timeout=timeout,
        follow_redirects=True,
        transport=transport,
    )


def fetch(
    url: str,
    *,
    client: httpx.Client,
    max_size: int = DEFAULT_MAX_SIZE,
) -> FetchResult:
    """Fetch ``url`` and return its HTML body up to ``max_size`` bytes.

    Raises :class:`FetchError` on any HTTP or network problem. The
    caller is responsible for closing the client.
    """
    try:
        with client.stream("GET", url) as response:
            if response.status_code >= 400:
                raise FetchError(
                    f"HTTP {response.status_code} for {url}"
                )
            content_type = response.headers.get("content-type", "")
            # We technically accept anything — some origins mis-label
            # HTML as application/octet-stream — but warn on obvious
            # non-HTML to fail fast.
            if "html" not in content_type.lower() and "xml" not in content_type.lower():
                if content_type:
                    raise FetchError(
                        f"Unexpected content-type {content_type!r} for {url}"
                    )

            buf = bytearray()
            for chunk in response.iter_bytes():
                buf.extend(chunk)
                if len(buf) > max_size:
                    raise FetchError(
                        f"Response exceeds max size {max_size} bytes for {url}"
                    )

            # Let httpx/chardet figure out the encoding from headers
            # or a BOM. We decode with replace so a stray latin-1 byte
            # on an otherwise utf-8 page doesn't blow up.
            encoding = response.encoding or "utf-8"
            try:
                html = buf.decode(encoding, errors="replace")
            except LookupError:
                html = buf.decode("utf-8", errors="replace")

            return FetchResult(
                url=str(response.url),
                html=html,
                content_type=content_type,
            )
    except httpx.HTTPError as exc:
        raise FetchError(f"network error for {url}: {exc}") from exc
