"""Create a LinkedIn share via the REST Posts API (/rest/posts).

The modern Posts API replaces the legacy /v2/ugcPosts and /v2/shares. A post is
one JSON document:

    {
      "author": "urn:li:person:xxx",        # or urn:li:organization:xxx
      "commentary": "the text body",
      "visibility": "PUBLIC",
      "distribution": {"feedDistribution": "MAIN_FEED",
                       "targetEntities": [], "thirdPartyDistributionChannels": []},
      "lifecycleState": "PUBLISHED",
      "isReshareDisabledByAuthor": false
    }

Optional content:
  - **--link** (article URL): attach an `article` content object.
  - **--media** (image): each file goes through the Images API initializeUpload
    flow → PUT bytes → reference the urn:li:image:xxx in `content.media`. Posts
    API takes ONE media object, so the first image wins.

On 201 LinkedIn returns the post URN in the `x-restli-id`/`x-linkedin-id`
header. Returns (post_urn, web_url) where web_url is the feed permalink.
"""
from __future__ import annotations

import requests

from .auth import LinkedInError, Session

REST = "/rest/posts"
IMAGES_INIT = "/rest/images?action=initializeUpload"


def _initialize_image_upload(session: Session, timeout: float = 30.0) -> tuple[str, str]:
    """Images API step 1: reserve an upload slot. Returns (upload_url, image_urn)."""
    body = {"initializeUploadRequest": {"owner": session.author_urn}}
    r = requests.post(f"{session.base}{IMAGES_INIT}",
                      headers=session.headers({"Content-Type": "application/json"}),
                      json=body, timeout=timeout)
    if r.status_code not in (200, 201):
        raise LinkedInError(f"images initializeUpload HTTP {r.status_code}: {r.text[:300]}")
    val = r.json()["value"]
    return val["uploadUrl"], val["image"]


def _upload_image(upload_url: str, path: str, token: str, timeout: float = 120.0) -> None:
    """Images API step 2: PUT the raw bytes to the returned upload URL."""
    with open(path, "rb") as f:
        data = f.read()
    r = requests.put(upload_url, headers={"Authorization": f"Bearer {token}"},
                     data=data, timeout=timeout)
    if r.status_code not in (200, 201):
        raise LinkedInError(f"image PUT HTTP {r.status_code}: {r.text[:300]}")


def upload_image(session: Session, path: str) -> str:
    """Full image upload: init → PUT bytes. Returns the urn:li:image:xxx."""
    upload_url, image_urn = _initialize_image_upload(session)
    _upload_image(upload_url, path, session.token)
    return image_urn


def build_post(session: Session, text: str, media: list[str] | None = None,
               link: str | None = None, title: str | None = None,
               image_urn: str | None = None) -> dict:
    """Assemble the /rest/posts request body. `image_urn` is pre-uploaded media."""
    post: dict = {
        "author": session.author_urn,
        "commentary": text or "",
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    if image_urn:
        media_obj: dict = {"id": image_urn}
        if title:
            media_obj["title"] = title
        post["content"] = {"media": media_obj}
    elif link:
        article: dict = {"source": link}
        if title:
            article["title"] = title
        post["content"] = {"article": article}
    return post


def create_post(session: Session, text: str, media: list[str] | None = None,
                link: str | None = None, title: str | None = None,
                timeout: float = 30.0) -> tuple[str, str]:
    """Publish a share. Returns (post_urn, web_url). Raises LinkedInError."""
    image_urn = None
    media = media or []
    if media:
        # Posts API carries a single media object; first image wins.
        image_urn = upload_image(session, media[0])
    body = build_post(session, text, media=media, link=link, title=title,
                      image_urn=image_urn)
    r = requests.post(f"{session.base}{REST}",
                      headers=session.headers({"Content-Type": "application/json"}),
                      json=body, timeout=timeout)
    if r.status_code not in (200, 201):
        raise LinkedInError(f"posts HTTP {r.status_code}: {r.text[:300]}")
    post_urn = (r.headers.get("x-restli-id") or r.headers.get("x-linkedin-id")
                or (r.json() or {}).get("id", ""))
    return post_urn, _web_url(post_urn)


def _web_url(post_urn: str) -> str:
    """urn:li:share:123 / urn:li:ugcPost:123 → feed permalink (best-effort)."""
    if not post_urn:
        return ""
    return f"https://www.linkedin.com/feed/update/{post_urn}/"
