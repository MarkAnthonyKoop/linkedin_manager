"""Read from LinkedIn — honestly scoped to what the API actually allows.

LinkedIn has **no public read API for arbitrary profiles or posts**. Anything a
marketing manager can read programmatically is limited to:

  1. **Your own organization's content + analytics** (gated behind the
     Community Management API approval). `org_share_statistics` and `org_posts`
     code that path against /rest/organizationalEntityShareStatistics and
     /rest/posts?q=author. They run only when creds + an approved app exist.

  2. **Arbitrary profile / competitor scraping** — there is NO sanctioned API.
     The only ways are browser-driven (cookies via the `chrome_auth` sibling,
     or the `~/claude/computer_control/` GUI toolkit). LinkedIn's User Agreement
     forbids automated scraping and bans accounts that do it; `scrape_profile`
     is a deliberate stub that points at those tools and raises rather than
     silently faking data. See research.md §"Scraping reality".

All API readers return flat dicts so callers don't parse LinkedIn envelopes.
"""
from __future__ import annotations

import requests

from .auth import LinkedInError, Session

ORG_STATS = "/rest/organizationalEntityShareStatistics"
POSTS = "/rest/posts"


def org_share_statistics(session: Session, org_urn: str | None = None,
                         timeout: float = 20.0) -> dict:
    """Lifetime share statistics for an org you administer (Community Mgmt API).

    Requires r_organization_social / rw_organization_admin on an approved app.
    Returns the flattened totalShareStatistics dict (impressions, clicks,
    likes, comments, shares, engagement).
    """
    org_urn = org_urn or session.author_urn
    if not org_urn.startswith("urn:li:organization:"):
        raise LinkedInError(
            f"org statistics needs an organization URN, got {org_urn!r}. "
            "Set LINKEDIN_AUTHOR_URN to urn:li:organization:xxx or pass org_urn."
        )
    params = {"q": "organizationalEntity", "organizationalEntity": org_urn}
    r = requests.get(f"{session.base}{ORG_STATS}", headers=session.headers(),
                     params=params, timeout=timeout)
    if r.status_code != 200:
        raise LinkedInError(f"org statistics HTTP {r.status_code}: {r.text[:300]}")
    elements = r.json().get("elements", [])
    stats = (elements[0].get("totalShareStatistics", {}) if elements else {})
    return {
        "org": org_urn,
        "impressions": stats.get("impressionCount", 0),
        "clicks": stats.get("clickCount", 0),
        "likes": stats.get("likeCount", 0),
        "comments": stats.get("commentCount", 0),
        "shares": stats.get("shareCount", 0),
        "engagement": stats.get("engagement", 0.0),
    }


def org_posts(session: Session, org_urn: str | None = None, count: int = 10,
              timeout: float = 20.0) -> list[dict]:
    """Recent posts authored by an org you administer (Posts API finder).

    Requires the Community Management API. Returns flat dicts:
    {urn, text, created_at, visibility}.
    """
    org_urn = org_urn or session.author_urn
    params = {"q": "author", "author": org_urn, "count": count, "sortBy": "LAST_MODIFIED"}
    r = requests.get(f"{session.base}{POSTS}", headers=session.headers(),
                     params=params, timeout=timeout)
    if r.status_code != 200:
        raise LinkedInError(f"posts finder HTTP {r.status_code}: {r.text[:300]}")
    out = []
    for el in r.json().get("elements", []):
        out.append({
            "urn": el.get("id", ""),
            "text": el.get("commentary", ""),
            "created_at": el.get("createdAt", 0),
            "visibility": el.get("visibility", ""),
        })
    return out


def scrape_profile(identifier: str) -> list[dict]:
    """Scrape an arbitrary profile/company's public posts — NOT implemented.

    There is no sanctioned LinkedIn API for this. Doing it means browser-driven
    automation against your logged-in session, which violates LinkedIn's User
    Agreement (automated scraping is banned and gets accounts restricted).

    To build it deliberately, wire one of:
      - `~/claude/chrome_auth/` — pull www.linkedin.com cookies from your live
        Chrome, then GET the Voyager web JSON endpoints with those cookies.
      - `~/claude/computer_control/` — drive the LinkedIn web UI by keyboard
        (cmd+L navigate, cmd+F find) and screencapture → read the rendered page.

    Either path carries real account-ban risk; gate it behind explicit opt-in.
    See research.md §"Scraping reality" for the legal/ToS posture.
    """
    raise NotImplementedError(
        "Arbitrary LinkedIn profile/competitor scraping has no sanctioned API. "
        "Wire chrome_auth (cookies) or ~/claude/computer_control/ (GUI) behind "
        "explicit opt-in — see linkedin_manager/research.md and the docstring. "
        f"(requested identifier={identifier!r})"
    )
