# linkedin_manager — agent operating notes

Agent-only delta. User-facing usage, commands, and architecture live in
`README.md`; the API research lives in `research.md`. Read both first.

## What this is
A **gated** `*_manager` per `~/claude/social_publisher/MANAGER_SPEC.md`. The live
HTTP path is real and coded to LinkedIn's docs, but `auth.have_creds()` returns
`False` until `LINKEDIN_ACCESS_TOKEN` + `LINKEDIN_AUTHOR_URN` are set, so the
post contract skips rather than running. Do NOT remove the gate or fake network.

## House standards (enforce on every edit)
- `from __future__ import annotations` at the top of every `.py` (Python 3.9 — PEP
  604 `X | None` must stay an un-evaluated annotation string).
- Files ≤200 lines, one focus each. HTTP only via `requests`.
- API errors → `raise LinkedInError(f"... HTTP {code}: {body[:300]}")`.
- The post contract is non-negotiable: `_do_post(post, dry_run)` returns a
  `PostResult`; no creds → `skip`; `--dry-run` → `skip` and NEVER networks; any
  exception is wrapped to `fail` by `social_publisher.contract.run_post`.

## Run / test
```bash
PYTHONPATH=/Users/marknadon/claude /usr/bin/python3 -m pytest ~/claude/linkedin_manager/tests/ -q
PYTHONPATH=/Users/marknadon/claude /usr/bin/python3 -m linkedin_manager post --text hi --dry-run --json
PYTHONPATH=/Users/marknadon/claude /usr/bin/python3 -m social_publisher post --to linkedin --text hi --dry-run
```
`pytest` + `requests` are installed for `/usr/bin/python3` only — use that interpreter.
Tests are fully offline: monkeypatch `post.requests` / `scrape.requests`; never hit
the network. Don't add live-network tests.

## To operate it live (human-only steps — see research.md for detail)
1. Create an app at developer.linkedin.com, request the "Share on LinkedIn" +
   "Sign In with LinkedIn using OpenID Connect" products (free). For org pages /
   analytics, apply for the **Community Management API** (review required).
2. Run the 3-legged OAuth flow to mint a token with `w_member_social` (member) or
   `w_organization_social` + `r_organization_social` (org). Member tokens ≈60 days.
3. Get the author URN: OpenID `/v2/userinfo` → `sub` → `urn:li:person:{sub}`; org
   URNs come from the org admin / `organizationAcls` API.
4. Export `LINKEDIN_ACCESS_TOKEN` and `LINKEDIN_AUTHOR_URN` (and optionally
   `LINKEDIN_VERSION`). These are secrets — do not commit them.

## Gotchas
- `LinkedIn-Version` is a `YYYYMM` stamp that LinkedIn expires ~yearly; bump
  `auth.DEFAULT_VERSION` if the API starts 426-ing on version.
- The Posts API returns the new post's URN in the `x-restli-id` header, not the
  body — `post._web_url` builds the permalink from it.
- `scrape_profile` is a deliberate `NotImplementedError` stub: arbitrary profile
  scraping has no sanctioned API and violates LinkedIn's User Agreement. If asked
  to implement it, wire `chrome_auth`/`computer_control` behind explicit opt-in
  and surface the ban risk — never silently scrape.
