"""Tests for the httpx wrapper — all offline via MockTransport."""

import pytest
import httpx

from ogp_fetch.fetcher import FetchError, build_client, fetch


HTML_BODY = (
    b"<!DOCTYPE html><html><head>"
    b"<meta property='og:title' content='Mocked'>"
    b"</head></html>"
)


def _mock(handler):
    transport = httpx.MockTransport(handler)
    return build_client(transport=transport)


def test_fetch_200_returns_html():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=HTML_BODY,
            headers={"content-type": "text/html; charset=utf-8"},
        )

    with _mock(handler) as client:
        result = fetch("https://example.com/", client=client)
    assert "Mocked" in result.html
    assert "text/html" in result.content_type


def test_fetch_404_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, content=b"not found")

    with _mock(handler) as client:
        with pytest.raises(FetchError) as exc:
            fetch("https://example.com/missing", client=client)
    assert "404" in str(exc.value)


def test_fetch_non_html_content_type_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"{}",
            headers={"content-type": "application/json"},
        )

    with _mock(handler) as client:
        with pytest.raises(FetchError):
            fetch("https://example.com/api.json", client=client)


def test_fetch_size_cap_triggers():
    big = b"<html><head><title>x</title></head></html>" + b"." * 5000

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=big,
            headers={"content-type": "text/html"},
        )

    with _mock(handler) as client:
        with pytest.raises(FetchError) as exc:
            fetch("https://example.com/", client=client, max_size=500)
    assert "max size" in str(exc.value)


def test_fetch_sends_user_agent_header():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["ua"] = request.headers.get("user-agent", "")
        return httpx.Response(
            200,
            content=HTML_BODY,
            headers={"content-type": "text/html"},
        )

    with _mock(handler) as client:
        fetch("https://example.com/", client=client)
    assert captured["ua"].startswith("ogp-fetch/")


def test_fetch_network_error_wrapped():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    with _mock(handler) as client:
        with pytest.raises(FetchError) as exc:
            fetch("https://example.com/", client=client)
    assert "network error" in str(exc.value)


def test_build_client_defaults_follow_redirects():
    client = build_client()
    assert client.follow_redirects is True
    client.close()
