"""Tests for the CLI surface — all offline."""

import io
import json

import httpx
import pytest

from ogp_fetch import cli
from ogp_fetch.fetcher import build_client


OG_HTML = """
<!DOCTYPE html>
<html>
<head>
<meta property="og:title" content="Hello World">
<meta property="og:description" content="An example page">
<meta property="og:image" content="/static/hero.png">
<meta property="og:url" content="https://example.com/hello">
<link rel="canonical" href="https://example.com/hello">
<title>Hello (fallback)</title>
</head>
</html>
"""


def _make_factory(handler):
    def factory(*, timeout, user_agent):
        transport = httpx.MockTransport(handler)
        return build_client(
            timeout=timeout,
            user_agent=user_agent,
            transport=transport,
        )
    return factory


def test_stdin_mode_no_resolve_exit_0():
    stdin = io.StringIO(OG_HTML)
    stderr = io.StringIO()
    code, data = cli._run(
        "-",
        no_resolve=True,
        user_agent="test",
        timeout=5.0,
        max_size=10_000,
        base_url=None,
        stdin=stdin,
        stderr=stderr,
    )
    assert code == 0
    assert data.title == "Hello World"
    # og wins over <title>
    assert data.title != "Hello (fallback)"


def test_stdin_no_resolve_requires_dash(capsys):
    code = cli.main(["https://example.com/", "--no-resolve"])
    captured = capsys.readouterr()
    assert code == 2
    assert "requires '-'" in captured.err


def test_stdin_with_base_url_resolves_image(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(OG_HTML))
    # Bypass fetch: no-resolve + base-url lets us test resolution via stdin.
    stdin = io.StringIO(OG_HTML)
    stderr = io.StringIO()
    code, data = cli._run(
        "-",
        no_resolve=True,
        user_agent="test",
        timeout=5.0,
        max_size=10_000,
        base_url="https://example.com/",
        stdin=stdin,
        stderr=stderr,
    )
    assert code == 0
    assert data.image == "https://example.com/static/hero.png"


def test_fetch_mode_success_exit_0():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=OG_HTML.encode("utf-8"),
            headers={"content-type": "text/html"},
        )

    stderr = io.StringIO()
    code, data = cli._run(
        "https://example.com/hello",
        no_resolve=False,
        user_agent="test",
        timeout=5.0,
        max_size=100_000,
        base_url=None,
        stdin=io.StringIO(""),
        stderr=stderr,
        client_factory=_make_factory(handler),
    )
    assert code == 0
    assert data.title == "Hello World"
    assert data.image.startswith("https://example.com/")


def test_fetch_mode_404_exit_2():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    stderr = io.StringIO()
    code, data = cli._run(
        "https://example.com/missing",
        no_resolve=False,
        user_agent="test",
        timeout=5.0,
        max_size=100_000,
        base_url=None,
        stdin=io.StringIO(""),
        stderr=stderr,
        client_factory=_make_factory(handler),
    )
    assert code == 2
    assert data is None
    assert "404" in stderr.getvalue()


def test_empty_html_exit_1():
    stdin = io.StringIO("<html><head></head><body></body></html>")
    stderr = io.StringIO()
    code, data = cli._run(
        "-",
        no_resolve=True,
        user_agent="test",
        timeout=5.0,
        max_size=10_000,
        base_url=None,
        stdin=stdin,
        stderr=stderr,
    )
    assert code == 1
    assert data is not None
    assert "no OGP" in stderr.getvalue()


def test_main_json_output_is_parseable(capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(OG_HTML))
    code = cli.main(["-", "--no-resolve", "--format", "json"])
    captured = capsys.readouterr()
    assert code == 0
    parsed = json.loads(captured.out)
    assert parsed["title"] == "Hello World"


def test_main_markdown_output(capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(OG_HTML))
    code = cli.main(["-", "--no-resolve", "--format", "markdown", "--base-url", "https://example.com/"])
    captured = capsys.readouterr()
    assert code == 0
    assert "[Hello World]" in captured.out
    assert "> An example page" in captured.out
    assert "https://example.com/static/hero.png" in captured.out


def test_main_human_output(capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(OG_HTML))
    code = cli.main(["-", "--no-resolve", "--format", "human"])
    captured = capsys.readouterr()
    assert code == 0
    assert "title: Hello World" in captured.out


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert "ogp-fetch" in captured.out
