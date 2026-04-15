"""Command-line entry point for ogp-fetch."""

from __future__ import annotations

import argparse
import sys
from typing import Optional

from ogp_fetch import __version__
from ogp_fetch.extractor import extract
from ogp_fetch.fetcher import (
    DEFAULT_MAX_SIZE,
    DEFAULT_TIMEOUT,
    DEFAULT_USER_AGENT,
    FetchError,
    build_client,
    fetch,
)
from ogp_fetch.formatters import FORMATTERS
from ogp_fetch.normalizer import normalize


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ogp-fetch",
        description=(
            "Extract Open Graph / Twitter Card metadata from a URL "
            "(or HTML on stdin). Emits JSON by default."
        ),
    )
    p.add_argument(
        "url",
        help="URL to fetch, or '-' to read HTML from stdin.",
    )
    p.add_argument(
        "--format",
        choices=list(FORMATTERS.keys()),
        default="json",
        help="Output format (default: json).",
    )
    p.add_argument(
        "--user-agent",
        default=DEFAULT_USER_AGENT,
        help=f"User-Agent header (default: {DEFAULT_USER_AGENT}).",
    )
    p.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="HTTP timeout in seconds (default: 10).",
    )
    p.add_argument(
        "--max-size",
        type=int,
        default=DEFAULT_MAX_SIZE,
        metavar="BYTES",
        help=f"Max response size in bytes (default: {DEFAULT_MAX_SIZE}).",
    )
    p.add_argument(
        "--base-url",
        default=None,
        help=(
            "Base URL to resolve relative links against when reading "
            "from stdin. Defaults to the fetched URL in HTTP mode."
        ),
    )
    p.add_argument(
        "--no-resolve",
        action="store_true",
        help=(
            "Skip HTTP entirely and parse HTML from stdin only. "
            "Requires '-' as the URL argument."
        ),
    )
    p.add_argument(
        "--version",
        action="version",
        version=f"ogp-fetch {__version__}",
    )
    return p


def _run(
    url_arg: str,
    *,
    no_resolve: bool,
    user_agent: str,
    timeout: float,
    max_size: int,
    base_url: Optional[str],
    stdin: "object",
    stderr: "object",
    client_factory=build_client,
):
    """Core logic, separated for testability.

    Returns a tuple ``(exit_code, data_or_none)``. Callers turn the
    data into text via a formatter.
    """

    is_stdin = url_arg == "-"

    if no_resolve and not is_stdin:
        print(
            "ogp-fetch: --no-resolve requires '-' as URL argument",
            file=stderr,
        )
        return 2, None

    if is_stdin:
        html = stdin.read()
        if isinstance(html, bytes):
            html = html.decode("utf-8", errors="replace")
        resolved_base = base_url  # may be None
    else:
        try:
            client = client_factory(timeout=timeout, user_agent=user_agent)
        except Exception as exc:  # pragma: no cover - defensive
            print(f"ogp-fetch: client init failed: {exc}", file=stderr)
            return 2, None
        try:
            with client:
                result = fetch(url_arg, client=client, max_size=max_size)
        except FetchError as exc:
            print(f"ogp-fetch: {exc}", file=stderr)
            return 2, None
        html = result.html
        resolved_base = base_url or result.url

    raw = extract(html)
    data = normalize(raw, base_url=resolved_base)

    if data.is_empty():
        print(
            "ogp-fetch: no OGP / Twitter / <title> metadata found",
            file=stderr,
        )
        return 1, data

    return 0, data


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    code, data = _run(
        args.url,
        no_resolve=args.no_resolve,
        user_agent=args.user_agent,
        timeout=args.timeout,
        max_size=args.max_size,
        base_url=args.base_url,
        stdin=sys.stdin,
        stderr=sys.stderr,
    )

    if data is not None:
        formatter = FORMATTERS[args.format]
        sys.stdout.write(formatter(data))
        sys.stdout.write("\n")

    return code
