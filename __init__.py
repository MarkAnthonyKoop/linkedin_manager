"""linkedin_manager — post to and (where allowed) read from LinkedIn.

A GATED leaf of the marketing toolkit. The live HTTP path is coded against
LinkedIn's REST API (Posts API + Images API) but the platform is gated: posting
on behalf of a member needs the `w_member_social` scope on a registered app,
and org/page posting plus analytics need Community Management API approval. So
`have_creds()` returns False until LINKEDIN_ACCESS_TOKEN + LINKEDIN_AUTHOR_URN
are set, and the manager skips cleanly until then.

    from linkedin_manager import login, create_post, org_share_statistics
    s = login()
    urn, url = create_post(s, "hello", link="https://example.com")

See research.md for the API tiers, OAuth scopes, rate limits, scraping reality,
and the exact go-live steps. Auth resolves from env (see auth.py).
"""
from __future__ import annotations

from .auth import LinkedInError, Session, have_creds, login, whoami
from .post import create_post, upload_image
from .scrape import org_posts, org_share_statistics, scrape_profile

__all__ = [
    "login",
    "have_creds",
    "whoami",
    "Session",
    "LinkedInError",
    "create_post",
    "upload_image",
    "org_share_statistics",
    "org_posts",
    "scrape_profile",
]
__version__ = "0.1.0"
