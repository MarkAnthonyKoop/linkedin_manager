"""Scrape paths: org analytics parsing, org-URN guard, profile stub raises. No network."""
from __future__ import annotations

import pytest

from linkedin_manager import scrape
from linkedin_manager.auth import LinkedInError, Session


def _org():
    return Session(token="t", author_urn="urn:li:organization:42")


def _person():
    return Session(token="t", author_urn="urn:li:person:ABC")


def test_scrape_profile_is_stub_pointing_at_browser_tools():
    with pytest.raises(NotImplementedError) as e:
        scrape.scrape_profile("some-company")
    msg = str(e.value)
    assert "chrome_auth" in msg and "computer_control" in msg


def test_org_stats_rejects_person_urn():
    with pytest.raises(LinkedInError) as e:
        scrape.org_share_statistics(_person())
    assert "organization" in str(e.value).lower()


def test_org_stats_flattens_total_share_statistics(monkeypatch):
    class Resp:
        status_code = 200

        def json(self):
            return {"elements": [{"totalShareStatistics": {
                "impressionCount": 100, "clickCount": 7, "likeCount": 5,
                "commentCount": 2, "shareCount": 1, "engagement": 0.15}}]}

    captured = {}

    def fake_get(url, headers=None, params=None, timeout=None):
        captured["params"] = params
        return Resp()

    monkeypatch.setattr(scrape.requests, "get", fake_get)
    out = scrape.org_share_statistics(_org())
    assert out["impressions"] == 100 and out["clicks"] == 7
    assert out["likes"] == 5 and out["engagement"] == 0.15
    assert captured["params"]["organizationalEntity"] == "urn:li:organization:42"


def test_org_posts_flattens_elements(monkeypatch):
    class Resp:
        status_code = 200

        def json(self):
            return {"elements": [
                {"id": "urn:li:share:1", "commentary": "hi", "createdAt": 123,
                 "visibility": "PUBLIC"}]}

    monkeypatch.setattr(scrape.requests, "get", lambda *a, **k: Resp())
    rows = scrape.org_posts(_org())
    assert rows[0]["urn"] == "urn:li:share:1" and rows[0]["text"] == "hi"
