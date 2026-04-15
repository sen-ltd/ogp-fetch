"""Tests for output formatters."""

import json

from ogp_fetch.formatters import as_human, as_json, as_markdown
from ogp_fetch.normalizer import OgpData, TwitterCard


def _sample() -> OgpData:
    return OgpData(
        url="https://example.com/post",
        title="Hello",
        description="A line\nand another",
        image="https://example.com/img.png",
        image_alt="cover",
        site_name="Example",
        type="article",
        locale="en_US",
        twitter=TwitterCard(card="summary", site="@ex", creator="@a"),
        canonical="https://example.com/post",
        favicon="https://example.com/favicon.ico",
    )


def test_json_is_valid_json():
    out = as_json(_sample())
    parsed = json.loads(out)
    assert parsed["title"] == "Hello"
    assert parsed["twitter"]["card"] == "summary"
    assert parsed["image"] == "https://example.com/img.png"


def test_json_preserves_unicode():
    data = OgpData(url="https://ex.com/", title="日本語タイトル")
    parsed = json.loads(as_json(data))
    assert parsed["title"] == "日本語タイトル"


def test_human_output_contains_all_keys():
    out = as_human(_sample())
    assert "title: Hello" in out
    assert "twitter.card: summary" in out
    assert "image: https://example.com/img.png" in out


def test_human_shows_dash_for_missing():
    data = OgpData(url="https://x.com/", title="T")
    out = as_human(data)
    assert "description: -" in out


def test_markdown_link_card_layout():
    out = as_markdown(_sample())
    assert out.startswith("[Hello](https://example.com/post)")
    assert "> A line" in out
    assert "> and another" in out
    assert "![cover](https://example.com/img.png)" in out


def test_markdown_omits_missing_pieces():
    data = OgpData(
        url="https://x.com/",
        title="Only title",
        canonical="https://x.com/",
    )
    out = as_markdown(data)
    assert out == "[Only title](https://x.com/)"


def test_markdown_with_no_link_falls_back_to_bold():
    data = OgpData(url=None, title="No URL")
    out = as_markdown(data)
    assert out.startswith("**No URL**")
