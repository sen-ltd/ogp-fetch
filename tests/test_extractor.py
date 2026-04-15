"""Tests for the pure HTML extractor."""

from ogp_fetch.extractor import extract


SIMPLE_OG = """
<!DOCTYPE html>
<html>
<head>
<meta property="og:title" content="Hello World">
<meta property="og:description" content="An example page">
<meta property="og:image" content="https://example.com/hero.png">
<meta property="og:type" content="article">
<meta property="og:locale" content="en_US">
<meta property="og:site_name" content="Example">
<meta property="og:url" content="https://example.com/hello">
<title>Hello (fallback)</title>
</head>
<body><p>body</p></body>
</html>
"""


def test_extracts_all_og_tags():
    raw = extract(SIMPLE_OG)
    assert raw["og:title"] == "Hello World"
    assert raw["og:description"] == "An example page"
    assert raw["og:image"] == "https://example.com/hero.png"
    assert raw["og:type"] == "article"
    assert raw["og:locale"] == "en_US"
    assert raw["og:site_name"] == "Example"
    assert raw["og:url"] == "https://example.com/hello"


def test_extracts_title_tag():
    raw = extract(SIMPLE_OG)
    assert raw["__title__"] == "Hello (fallback)"


def test_extracts_twitter_card():
    html = """
    <html><head>
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:site" content="@example">
    <meta name="twitter:creator" content="@alice">
    <meta name="twitter:title" content="Twitter Title">
    <meta name="twitter:image" content="https://example.com/tw.png">
    </head></html>
    """
    raw = extract(html)
    assert raw["twitter:card"] == "summary_large_image"
    assert raw["twitter:site"] == "@example"
    assert raw["twitter:creator"] == "@alice"
    assert raw["twitter:title"] == "Twitter Title"
    assert raw["twitter:image"] == "https://example.com/tw.png"


def test_meta_description_name_attribute():
    html = """
    <html><head>
    <meta name="description" content="Plain meta description">
    <title>Page</title>
    </head></html>
    """
    raw = extract(html)
    assert raw["__description__"] == "Plain meta description"
    assert raw["__title__"] == "Page"


def test_canonical_and_favicon_links():
    html = """
    <html><head>
    <link rel="canonical" href="https://example.com/foo">
    <link rel="icon" href="/favicon.ico">
    </head></html>
    """
    raw = extract(html)
    assert raw["__canonical__"] == "https://example.com/foo"
    assert raw["__favicon__"] == "/favicon.ico"


def test_shortcut_icon_is_favicon():
    html = '<html><head><link rel="shortcut icon" href="/favicon.png"></head></html>'
    raw = extract(html)
    assert raw["__favicon__"] == "/favicon.png"


def test_html_entity_decoding_in_title():
    # &amp; becomes &, &#39; becomes '. This is handled by
    # convert_charrefs=True in the underlying parser.
    html = "<html><head><title>Tom &amp; Jerry&#39;s page</title></head></html>"
    raw = extract(html)
    assert raw["__title__"] == "Tom & Jerry's page"


def test_html_entity_decoding_in_og_description():
    html = (
        '<html><head>'
        '<meta property="og:description" content="A &amp; B &lt; C">'
        '</head></html>'
    )
    raw = extract(html)
    assert raw["og:description"] == "A & B < C"


def test_empty_html_returns_empty_dict():
    assert extract("") == {}


def test_malformed_html_does_not_raise():
    html = "<html><head><meta property='og:title' content='x' <></head>"
    # Should not raise.
    raw = extract(html)
    # May or may not have extracted something, but must be a dict.
    assert isinstance(raw, dict)


def test_first_wins_on_duplicate_tags():
    html = """
    <html><head>
    <meta property="og:title" content="First">
    <meta property="og:title" content="Second">
    </head></html>
    """
    raw = extract(html)
    assert raw["og:title"] == "First"


def test_image_alt_extracted():
    html = (
        '<html><head>'
        '<meta property="og:image:alt" content="A red square">'
        '</head></html>'
    )
    raw = extract(html)
    assert raw["og:image:alt"] == "A red square"


def test_meta_without_content_ignored():
    html = '<html><head><meta property="og:title"></head></html>'
    raw = extract(html)
    assert "og:title" not in raw


def test_parsing_stops_at_head_close():
    # Tags inside body shouldn't be picked up.
    html = """
    <html>
    <head><title>Head title</title></head>
    <body><meta property="og:title" content="Body tag"></body>
    </html>
    """
    raw = extract(html)
    assert raw.get("__title__") == "Head title"
    assert "og:title" not in raw
