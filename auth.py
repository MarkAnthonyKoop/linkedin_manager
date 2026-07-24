"""Resolve LinkedIn credentials and build an authenticated session.

LinkedIn auth is a 3-legged OAuth 2.0 *access token* you mint once (out of band)
and hand to this package via env. We never prompt and never run the OAuth dance
here — that needs a registered developer app, a browser redirect, and (for
org/page posting) app review. See research.md for the full go-live steps.

    LINKEDIN_ACCESS_TOKEN   the bearer token (member token lives ~60 days)   (required)
    LINKEDIN_AUTHOR_URN     urn:li:person:xxxx  or  urn:li:organization:xxxx (required)
    LINKEDIN_VERSION        LinkedIn-Version date stamp, YYYYMM (default below)

`have_creds()` gates the whole package: with no token+URN set the manager skips
cleanly (this is a GATED platform — see MANAGER_SPEC "Working vs gated").
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import requests

API_BASE = "https://api.linkedin.com"
# LinkedIn versions its REST API by month (YYYYMM). Each version is sunset ~12
# months after release; bump this before then. 202606 is the current (June 2026)
# stamp and sunsets 2027-06-15.
DEFAULT_VERSION = "202606"
RESTLI_VERSION = "2.0.0"


class LinkedInError(RuntimeError):
    pass


@dataclass(frozen=True)
class Session:
    token: str
    author_urn: str
    version: str = DEFAULT_VERSION
    base: str = API_BASE

    def headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        """Standard REST headers: bearer + version + Rest.li protocol 2.0."""
        h = {
            "Authorization": f"Bearer {self.token}",
            "LinkedIn-Version": self.version,
            "X-Restli-Protocol-Version": RESTLI_VERSION,
        }
        if extra:
            h.update(extra)
        return h

    @property
    def is_org(self) -> bool:
        return self.author_urn.startswith("urn:li:organization:")


def have_creds() -> bool:
    return bool(os.environ.get("LINKEDIN_ACCESS_TOKEN") and
                os.environ.get("LINKEDIN_AUTHOR_URN"))


def login() -> Session:
    """Build a Session from env. Raises LinkedInError if creds are missing."""
    token = os.environ.get("LINKEDIN_ACCESS_TOKEN")
    urn = os.environ.get("LINKEDIN_AUTHOR_URN")
    if not token or not urn:
        raise LinkedInError(
            "Missing creds. Set LINKEDIN_ACCESS_TOKEN and LINKEDIN_AUTHOR_URN "
            "(urn:li:person:xxx or urn:li:organization:xxx). See "
            "linkedin_manager/research.md for how to obtain them."
        )
    version = os.environ.get("LINKEDIN_VERSION", DEFAULT_VERSION)
    return Session(token=token, author_urn=urn, version=version)


def whoami(session: Session, timeout: float = 15.0) -> dict:
    """Hit the OpenID /v2/userinfo endpoint to verify the token resolves.

    Returns the userinfo claims (sub, name, email, …). The 'sub' claim is the
    member id; urn:li:person:{sub} is the author URN for member posting.
    """
    r = requests.get(f"{session.base}/v2/userinfo",
                     headers={"Authorization": f"Bearer {session.token}"},
                     timeout=timeout)
    if r.status_code != 200:
        raise LinkedInError(f"userinfo HTTP {r.status_code}: {r.text[:300]}")
    return r.json()
