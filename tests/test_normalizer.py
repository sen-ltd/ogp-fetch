"""Tests for the precedence + URL resolution normalizer."""

from ogp_fetch.normalizer import normalize


BASE = "https://example.com/blog/post.html"


def test_og_title_beats_twitter_and_html_title():
    raw = {
        "og:title": "OG",
        "twitter:title": "TW",
        "__title__": "HTML",
    }
    data = normalize(raw, BASE)
    assert data.title == "OG"


def test_twitter_title_used_when_og_missing():
    raw = {"twitter:title": "TW", "__title__": "HTML"}
    data = normalize(raw, BASE)
    assert data.title == "TW"


def test_html_title_used_as_last_resort():
    raw = {"__title__": "HTML only"}
    data = normalize(raw, BASE)
    assert data.title == "HTML only"


def test_description_precedence():
    raw = {
        "og:description": "OG desc",
        "twitter:description": "TW desc",
        "__description__": "Meta desc",
    }
    data = normalize(raw, BASE)
    assert data.description == "OG desc"

    data2 = normalize({"__description__": "Meta desc"}, BASE)
    assert data2.description == "Meta desc"


def test_relative_og_image_resolved_to_absolute():
    raw = {"og:title": "T", "og:image": "/static/hero.png"}
    data = normalize(raw, BASE)
    assert data.image == "https://example.com/static/hero.png"


def test_relative_same_directory_image():
    raw = {"og:title": "T", "og:image": "hero.png"}
    data = normalize(raw, BASE)
    assert data.image == "https://example.com/blog/hero.png"


def test_protocol_relative_url_resolved():
    raw = {"og:title": "T", "og:image": "//cdn.example.com/x.png"}
    data = normalize(raw, BASE)
    assert data.image == "https://cdn.example.com/x.png"


def test_absolute_image_passes_through():
    raw = {"og:title": "T", "og:image": "https://other.com/x.png"}
    data = normalize(raw, BASE)
    assert data.image == "https://other.com/x.png"


def test_canonical_resolved_from_link_tag():
    raw = {"og:title": "T", "__canonical__": "/canonical/path"}
    data = normalize(raw, BASE)
    assert data.canonical == "https://example.com/canonical/path"


def test_canonical_falls_back_to_og_url():
    raw = {"og:title": "T", "og:url": "/via-og"}
    data = normalize(raw, BASE)
    assert data.canonical == "https://example.com/via-og"


def test_favicon_resolved():
    raw = {"og:title": "T", "__favicon__": "/favicon.ico"}
    data = normalize(raw, BASE)
    assert data.favicon == "https://example.com/favicon.ico"


def test_no_base_url_leaves_relatives_untouched():
    raw = {"og:title": "T", "og:image": "/rel.png"}
    data = normalize(raw, base_url=None)
    assert data.image == "/rel.png"
    assert data.url is None


def test_twitter_card_fields_populated():
    raw = {
        "og:title": "T",
        "twitter:card": "summary",
        "twitter:site": "@ex",
        "twitter:creator": "@a",
    }
    data = normalize(raw, BASE)
    assert data.twitter.card == "summary"
    assert data.twitter.site == "@ex"
    assert data.twitter.creator == "@a"


def test_is_empty_when_nothing_found():
    assert normalize({}, BASE).is_empty() is True
    assert normalize({"og:type": "article"}, BASE).is_empty() is True


def test_is_empty_false_when_title_found():
    assert normalize({"__title__": "T"}, BASE).is_empty() is False


def test_twitter_image_fallback_for_image():
    raw = {"og:title": "T", "twitter:image": "/tw.png"}
    data = normalize(raw, BASE)
    assert data.image == "https://example.com/tw.png"


def test_blank_values_are_ignored_in_precedence():
    raw = {"og:title": "   ", "twitter:title": "Real"}
    data = normalize(raw, BASE)
    assert data.title == "Real"


def test_to_dict_round_trips():
    raw = {
        "og:title": "Hi",
        "og:description": "Desc",
        "og:image": "/img.png",
        "twitter:card": "summary",
    }
    d = normalize(raw, BASE).to_dict()
    assert d["title"] == "Hi"
    assert d["image"] == "https://example.com/img.png"
    assert d["twitter"]["card"] == "summary"
