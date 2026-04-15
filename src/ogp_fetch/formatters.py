"""Output formatters for :class:`OgpData`.

Three formats: ``json`` (default, parseable), ``human`` (grep-able
key: value pairs), and ``markdown`` (a link-card preview snippet you
can drop into a README or Slack message).
"""

from __future__ import annotations

import json as _json

from ogp_fetch.normalizer import OgpData


def as_json(data: OgpData, *, indent: int = 2) -> str:
    return _json.dumps(
        data.to_dict(),
        indent=indent,
        ensure_ascii=False,
        sort_keys=False,
    )


def _line(label: str, value: object) -> str:
    if value in (None, "", {}):
        return f"{label}: -"
    return f"{label}: {value}"


def as_human(data: OgpData) -> str:
    lines: list[str] = [
        _line("url", data.url),
        _line("title", data.title),
        _line("description", data.description),
        _line("image", data.image),
        _line("image_alt", data.image_alt),
        _line("site_name", data.site_name),
        _line("type", data.type),
        _line("locale", data.locale),
        _line("canonical", data.canonical),
        _line("favicon", data.favicon),
        _line("twitter.card", data.twitter.card),
        _line("twitter.site", data.twitter.site),
        _line("twitter.creator", data.twitter.creator),
    ]
    return "\n".join(lines)


def as_markdown(data: OgpData) -> str:
    """Render the metadata as a Markdown link-card preview.

    Pattern::

        [title](url)
        > description
        ![alt](image)

    Missing pieces are omitted cleanly.
    """
    title = data.title or data.url or "(untitled)"
    link = data.canonical or data.url
    lines: list[str] = []

    if link:
        lines.append(f"[{title}]({link})")
    else:
        lines.append(f"**{title}**")

    if data.description:
        for raw_line in data.description.splitlines():
            lines.append(f"> {raw_line}")

    if data.image:
        alt = data.image_alt or title
        lines.append(f"![{alt}]({data.image})")

    return "\n".join(lines)


FORMATTERS = {
    "json": as_json,
    "human": as_human,
    "markdown": as_markdown,
}
