"""Post body shape, headers, URN handling, media flow, web url. No real network.

The HTTP boundary (requests.post/put/get) is monkeypatched; we only assert on
the request shapes we build and the bits we parse back.
"""
from __future__ import annotations

import pytest

from linkedin_manager import auth, post as post_mod
from linkedin_manager.auth import Session
from linkedin_manager.post import _web_url, build_post


def _person():
    return Session(token="tok", author_urn="urn:li:person:ABC", version="202606")


def _org():
    return Session(token="tok", author_urn="urn:li:organization:42", version="202606")


def test_headers_carry_version_restli_and_bearer():
    h = _person().headers({"Content-Type": "application/json"})
    assert h["Authorization"] == "Bearer tok"
    assert h["LinkedIn-Version"] == "202606"
    assert h["X-Restli-Protocol-Version"] == "2.0.0"
    assert h["Content-Type"] == "application/json"


def test_is_org_distinguishes_urn_type():
    assert _org().is_org is True
    assert _person().is_org is False


def test_build_post_text_only_shape():
    body = build_post(_person(), "hello world")
    assert body["author"] == "urn:li:person:ABC"
    assert body["commentary"] == "hello world"
    assert body["visibility"] == "PUBLIC"
    assert body["lifecycleState"] == "PUBLISHED"
    assert body["distribution"]["feedDistribution"] == "MAIN_FEED"
    assert body["isReshareDisabledByAuthor"] is False
    assert "content" not in body  # no media, no link


def test_build_post_link_becomes_article():
    body = build_post(_person(), "see this", link="https://example.com/x", title="X")
    assert body["content"]["article"] == {"source": "https://example.com/x", "title": "X"}


def test_build_post_image_urn_becomes_media():
    body = build_post(_person(), "pic", image_urn="urn:li:image:IMG1", title="cap")
    assert body["content"]["media"] == {"id": "urn:li:image:IMG1", "title": "cap"}
    assert "article" not in body["content"]  # media wins over link


def test_build_post_image_takes_precedence_over_link():
    body = build_post(_person(), "x", link="https://e.com", image_urn="urn:li:image:I")
    assert "media" in body["content"] and "article" not in body["content"]


def test_web_url_from_post_urn():
    assert _web_url("urn:li:share:123") == \
        "https://www.linkedin.com/feed/update/urn:li:share:123/"
    assert _web_url("") == ""


def test_create_post_uploads_image_then_posts(monkeypatch):
    calls = {}

    def fake_upload(session, path):
        calls["uploaded"] = path
        return "urn:li:image:UP"

    class Resp:
        status_code = 201
        headers = {"x-restli-id": "urn:li:share:999"}

        def json(self):
            return {}

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["body"] = json
        calls["headers"] = headers
        return Resp()

    monkeypatch.setattr(post_mod, "upload_image", fake_upload)
    monkeypatch.setattr(post_mod.requests, "post", fake_post)

    urn, url = post_mod.create_post(_person(), "hi", media=["/tmp/a.png"])
    assert urn == "urn:li:share:999"
    assert url == "https://www.linkedin.com/feed/update/urn:li:share:999/"
    assert calls["uploaded"] == "/tmp/a.png"
    assert calls["body"]["content"]["media"]["id"] == "urn:li:image:UP"
    assert calls["headers"]["LinkedIn-Version"] == "202606"


def test_create_post_raises_on_error_status(monkeypatch):
    class Resp:
        status_code = 422
        text = "bad request"
        headers: dict = {}

        def json(self):
            return {}

    monkeypatch.setattr(post_mod.requests, "post",
                        lambda *a, **k: Resp())
    with pytest.raises(auth.LinkedInError) as e:
        post_mod.create_post(_person(), "hi")
    assert "422" in str(e.value)
