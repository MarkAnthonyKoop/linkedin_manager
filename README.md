# linkedin_manager

Post to (and, where LinkedIn actually permits, read from) LinkedIn — a **gated**
leaf of the `~/claude` marketing toolkit. It speaks the `social_publisher` post
contract, so `social_publisher post --to linkedin …` fans out here, and adds
LinkedIn-native read commands for monitoring.

**Gated** means: the live HTTP path is fully coded against LinkedIn's REST API
(Posts API + Images API), but the platform needs a registered developer app and
— for org pages and analytics — Community Management API approval. So
`have_creds()` returns `False` until you set the env vars below, and the manager
**skips cleanly** instead of erroring. The full API landscape, OAuth scopes,
rate limits, scraping reality, and the exact manual go-live steps are documented
in **[research.md](./research.md)** — read it before flipping creds on.

Status: v0.1.0, implemented 2026-06-19. Code is docs-driven (no live token yet);
tests are fully offline. Not yet under VCS. Next steps in §4.

## 1. User manual

```bash
# Post (the fan-out contract). Skips with no creds; never networks on --dry-run.
PYTHONPATH=~/claude python3 -m linkedin_manager post --text "hello" --json
PYTHONPATH=~/claude python3 -m linkedin_manager post --text "read this" \
    --link https://example.com/post --title "My article"
PYTHONPATH=~/claude python3 -m linkedin_manager post --text "pic" --media ./img.png

# Read (needs an approved org token — see research.md):
python3 -m linkedin_manager scrape --json                 # your org's lifetime analytics
python3 -m linkedin_manager scrape --posts --json         # your org's recent posts
python3 -m linkedin_manager scrape --profile some-company # raises: browser-only, see stub

# Utilities:
python3 -m linkedin_manager whoami      # verify the token via OpenID /v2/userinfo
python3 -m linkedin_manager research    # print the path to research.md
```

To go live you must set (see research.md §"Go-live" for how to obtain each):

| Env var | Meaning |
| --- | --- |
| `LINKEDIN_ACCESS_TOKEN` | 3-legged OAuth bearer token (member token ≈60 days) |
| `LINKEDIN_AUTHOR_URN` | `urn:li:person:xxx` (member) or `urn:li:organization:xxx` (page) |
| `LINKEDIN_VERSION` | optional; `LinkedIn-Version` stamp `YYYYMM` (default `202406`) |

## 2. Commands and I/O

- **`post`** — `social_publisher` contract. Flags: `--text`, `--media` (repeatable;
  Posts API carries one media object, so the first image is uploaded via the
  Images API `initializeUpload` → PUT → `urn:li:image:…` flow), `--link` (becomes
  an `article` content object), `--title`, `--dry-run`, `--json`. Prints exactly
  one `PostResult` JSON line. Returns `(post_urn, web_url)` internally.
- **`scrape`** (default) — `org_share_statistics`: lifetime impressions/clicks/
  likes/comments/shares/engagement for your org via
  `/rest/organizationalEntityShareStatistics`. Flat dict.
- **`scrape --posts`** — `org_posts`: your org's recent posts via the Posts API
  `author` finder. List of `{urn, text, created_at, visibility}`.
- **`scrape --profile X`** — arbitrary profile/competitor scraping. **No
  sanctioned API exists**; this raises `NotImplementedError` pointing at
  `chrome_auth` (cookies) and `~/claude/computer_control/` (GUI). It does not
  fake data. See research.md §"Scraping reality".
- **`whoami`** — calls OpenID `/v2/userinfo`; prints name / `sub` / email.
- **`research`** — prints the absolute path to `research.md`.

## 3. Theory of operation / architecture

```
__main__.py   argparse CLI; `post` via social_publisher.contract glue (PLATFORM="linkedin")
auth.py       env → Session(token, author_urn, version); have_creds() gates the package;
              headers() = bearer + LinkedIn-Version + X-Restli-Protocol-Version:2.0.0
post.py       build_post() → /rest/posts body; Images API upload; create_post() returns (urn, url)
scrape.py     org analytics/posts (Community Mgmt API); scrape_profile() = honest stub
```

`auth.have_creds()` is the single gate: the contract's `_do_post` returns
`PostResult.skip(...)` when it's `False`, so fan-out reports `[skip]` rather than
crashing. `--dry-run` short-circuits before any network call. Errors raise
`LinkedInError("HTTP {code}: {body[:300]}")`, which `run_post` converts to
`PostResult.fail`. Every `.py` opens with `from __future__ import annotations`
(this Mac runs Python 3.9). Files are ≤200 lines, one focus each.

## 4. Testing and status

```bash
PYTHONPATH=~/claude python3 -m pytest ~/claude/linkedin_manager/tests/ -q
```

Tests are offline (`requests` monkeypatched): post body shape + headers + URN
handling, image-upload-then-post flow, error→raise, skip-without-creds, dry-run,
org-analytics parsing, the org-URN guard, and the profile stub.

Done (2026-06-19): live Posts API + Images API path coded to docs; gated behind
`have_creds()`; org-analytics readers; profile-scrape stub; research.md; green
tests; CLI verified (`post --dry-run --json` → one JSON line; fan-out → `[skip]`).

Next steps:
- Mint a real token and validate the Posts API body against a live 201 (the
  `LinkedIn-Version` stamp and `x-restli-id` header parsing especially).
- If org posting is needed, file for Community Management API access and confirm
  the `w_organization_social` body distribution fields.
- Optionally wire `chrome_auth`/`computer_control` behind explicit opt-in to
  realise `scrape_profile` (mind the ToS — see research.md).
