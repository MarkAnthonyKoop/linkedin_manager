# LinkedIn API research — posting & reading

Snapshot captured **2026-06-19** for `linkedin_manager` (a **gated**
social-platform manager). Primary source is LinkedIn's official developer docs on
Microsoft Learn (`learn.microsoft.com/en-us/linkedin/…`), default doc version
`li-lms-2026-06`, plus the developer portal (`developer.linkedin.com`) and
LinkedIn's User Agreement. LinkedIn versions its REST API **monthly** (a
`LinkedIn-Version: YYYYMM` header) and sunsets each version ~12 months after
release, so treat version stamps and field names as fragile and re-check before
going live.

This package codes the **real** HTTP path to these docs but gates it behind
`auth.have_creds()`: with no `LINKEDIN_ACCESS_TOKEN` + `LINKEDIN_AUTHOR_URN`, the
manager skips. The gate exists because LinkedIn posting needs a registered
developer app, a 3-legged OAuth token, and — for org pages and analytics —
manual app review.

---

## 1. API products and access tiers

Access is split into **self-serve** products (added in the portal, no review) and
**gated** products under the **Marketing Developer Platform (MDP)** (review
required). Source: *Getting Access to LinkedIn APIs* (page updated 2026-06-03);
*Community Management Overview* (`li-lms-2026-06`, 2026-03-31); *Increasing
Access* (2026-04-29).

### Free / self-serve (any developer app)
| Product | Scopes granted | What it does |
| --- | --- | --- |
| **Sign In with LinkedIn using OpenID Connect** | `openid`, `profile`, `email` | Authenticate a member; read lite profile + email via `/v2/userinfo`. |
| **Share on LinkedIn** | `w_member_social` | Post / comment / like **on behalf of the authenticated member only**. |

With only these you can post **to a person's own feed** (`urn:li:person:…`
author) and upload media for it. You **cannot** post as a Page, read analytics, or
read anyone's content.

### Gated (LinkedIn review required) — Marketing Developer Platform
| Product | Access | Key scopes | Use |
| --- | --- | --- | --- |
| **Community Management API** | Application + review | `w_organization_social`, `r_organization_social`, `rw_organization_admin`, `r_organization_followers`, `r_member_postAnalytics` (≥202506), `r_member_profileAnalytics` (≥202504) | Manage Pages: org posts, comments, reactions, follower/page/share analytics. **What a marketing tool needs to read its own Page.** |
| **Advertising API** | Application + review | `rw_ads`, `r_ads_reporting`, `r_organization_admin`, plus org/member scopes | Ads + DSC; also grants org scopes. |

**Applying for the Community Management API:**
1. Create a **new** app with **no other products** on it (the CM API requires it be
   the only product, for legal/security reasons — the option is grayed out
   otherwise).
2. The app's associated **Company Page must be verified**.
3. On the Products tab click **Request access** and fill the access form (org +
   use case).
4. You first get **Development Tier**; to reach **Standard Tier** (production, no
   call limits) you separately apply and submit a **screencast** demonstrating each
   use case plus a technical sign-off.

**Tiers:** *Development Tier* — default on approval, rate-limited (§5), expected to
finish integration within 12 months. *Standard Tier* — production, no call limits,
granted only after vetting.

**Timeline honesty:** there is **no published SLA** for CM API approval — "evaluated
case-by-case with no fixed timeline," and LinkedIn "reserves the right to select
partners at its discretion … a partner might not be upgraded even if they meet the
minimum requirements."

### Free vs paid / gated reality
- **Free, self-serve, works today:** OIDC sign-in + Share on LinkedIn →
  `w_member_social`. Member posting to one's own feed needs no payment, only the
  standard Page-verified app.
- **Gated, no money but human review:** Community Management API — required to post
  as an **organization** or read **any** analytics, **own org only**.
- **There is no paid tier that simply buys higher organic limits.** Higher
  throughput comes from partner approval (Development → Standard), not money. The
  Advertising API involves ad spend but doesn't change organic posting limits.

---

## 2. OAuth scopes (exact strings)

Sources: *Getting Access*, *Increasing Access* (`li-lms-2026-06`), *Sign In with
OIDC*, *Posts API*.

### Free / self-serve
| Scope | Meaning |
| --- | --- |
| `openid` | OIDC authentication (returns an ID token). |
| `profile` | Member's lite profile: id, name, picture. |
| `email` | Member's primary email. |
| `w_member_social` | "Post, comment and like posts on behalf of an authenticated member." **Write-only** — a token with only this scope can POST/upload but cannot GET `/rest/images` or read posts. |

### Deprecated / legacy
- `r_liteprofile`, `r_emailaddress` — old "Sign In v1" scopes, **deprecated for new
  apps**; use OIDC `profile` + `email`.
- `r_basicprofile` — V1 "basic profile," now only under gated products (Ads / CM
  API). Not self-serve.

### Gated organization & admin (CM API or Ads API)
| Scope | Meaning | Restriction |
| --- | --- | --- |
| `w_organization_social` | Post/comment/like as your **organization**. | Page role ADMINISTRATOR / DSC_POSTER / CONTENT_ADMIN. |
| `r_organization_social` | Read your org's posts + engagement. | Same roles. |
| `rw_organization_admin` | Manage Pages + **retrieve reporting/analytics**. | Role **ADMINISTRATOR** — this is the scope that gates org analytics (`organizationalEntityShareStatistics`, follower stats). |
| `r_organization_followers` | Follower data (for mentions). | CM API. |
| `r_organization_social_feed` / `w_organization_social_feed` | Read/manage social actions for orgs you admin. | CM API. |
| `w_member_social_feed` | Create/modify/delete comments+reactions on your behalf. | CM API. |
| `r_member_postAnalytics` | Your posts' analytics (impressions, reactions, comments, shares). | CM API, **versions ≥ 202506**. |
| `r_member_profileAnalytics` | Your profile analytics (viewers, followers). | CM API, **versions ≥ 202504**. |

### Closed / not requestable
- **`r_member_social`** (read a member's own posts) is **CLOSED** — "not accepting
  access requests at this time." Consequence: posting as a person is free, but
  **reading a person's posts via the API is effectively unavailable**, and the
  Posts API author finder is in practice **org-only**.
- `r_compliance` / `w_compliance` — closed.

**Bottom line:** `openid`, `profile`, `email`, `w_member_social` are **free**.
Everything with `organization` in the name, plus `r_basicprofile`, post/profile
analytics, and reading arbitrary member content, is **gated** behind CM or Ads API.

---

## 3. REST posting endpoints

Source: *Posts API* (`li-lms-2026-06`, 2026-05-07). Base host
**`https://api.linkedin.com`**.

### Current: Posts API — `POST /rest/posts` (replaces `/v2/ugcPosts`)
Request body (`post.build_post` assembles exactly this):
```json
{
  "author": "urn:li:person:{id}",
  "commentary": "the text body",
  "visibility": "PUBLIC",
  "distribution": {
    "feedDistribution": "MAIN_FEED",
    "targetEntities": [],
    "thirdPartyDistributionChannels": []
  },
  "lifecycleState": "PUBLISHED",
  "isReshareDisabledByAuthor": false
}
```
- `author` — `urn:li:person:{id}` (member; `w_member_social`) or
  `urn:li:organization:{id}` (Page; `w_organization_social`).
- `commentary` — post text (~3,000 char max); supports `#hashtag` and
  `@[Name](urn:li:organization:ID)` mentions.
- `visibility` — `PUBLIC` | `CONNECTIONS` | `LOGGED_IN` | `CONTAINER`.
- `distribution.feedDistribution` — `MAIN_FEED` (normal) or `NONE` (dark/DSC).
- `lifecycleState` — **`PUBLISHED` is the only value accepted on creation.** There
  is **no native `SCHEDULED` state** — LinkedIn's API has no deferred publishing;
  schedule in your own backend and POST at send time.
- `content.article` — `{source, thumbnail (urn:li:image), title, description}`.
  LinkedIn does **not** scrape the URL; set the fields yourself.
- `content.media` — `{id: "urn:li:image:…"|"urn:li:video:…", altText/title}` (see §4).

### Required headers (all `/rest/` calls)
| Header | Value |
| --- | --- |
| `Authorization` | `Bearer {access_token}` |
| `LinkedIn-Version` | `YYYYMM` — **currently valid: `202606`** (any of 202507–202606 are Active in June 2026). `202606` sunsets **2027-06-15**. Stale version → HTTP 426. |
| `X-Restli-Protocol-Version` | `2.0.0` |
| `Content-Type` | `application/json` (on POST/PUT) |

### Response
`201 Created`; the new post's URN is in the **`x-restli-id`** response header (e.g.
`urn:li:share:6844785523593134080` or `urn:li:ugcPost:…`), **not the body**.
`post._web_url` builds `https://www.linkedin.com/feed/update/{urn}/` from it.

Other verbs (same resource): `GET /rest/posts/{url-encoded URN}`; partial update
via `POST /rest/posts/{urn}` + header `X-RestLi-Method: PARTIAL_UPDATE` +
`{"patch":{"$set":{…}}}` → 204; `DELETE /rest/posts/{urn}` → 204 (no batch
delete); author finder `GET /rest/posts?q=author&author={encoded URN}` (org-only in
practice — member read needs the closed `r_member_social`).

### Legacy (deprecated — don't build new)
- `POST /v2/ugcPosts` — prior generation, replaced by `/rest/posts`.
- `POST /v2/shares` — older Shares API.
- UGC/Content migration milestone **2023-06-30**; unversioned APIs sunset
  **2024-12-16**.

### Author URN — getting the person id
`GET https://api.linkedin.com/v2/userinfo` (Bearer only, no version header) →
`"sub"` is the member id → `urn:li:person:{sub}`. (Legacy `/v2/me` returns the same
`id`.) Org URNs (`urn:li:organization:{id}`) come from the Organization Access
Control API on an approved app.

---

## 4. Image / video upload

Source: *Images API* (`li-lms-2026-06`, updated 2026-02-02). Videos API is the same
pattern at `/rest/videos`.

1. **initializeUpload** —
   `POST /rest/images?action=initializeUpload` with
   `{"initializeUploadRequest": {"owner": "urn:li:person:…"}}` →
   `200`, `value.uploadUrl` + `value.image` (`urn:li:image:…`). (`owner` may be a
   person or org URN.) `post._initialize_image_upload` does this.
2. **Upload bytes** — `PUT`/`POST` the raw file to `uploadUrl` (Bearer auth).
   Images are a single upload; large videos use chunked multipart parts + a
   `finalizeUpload` action. `post._upload_image` does the PUT.
3. **Reference** — put the `urn:li:image:…` in the post's `content.media.id`
   (optionally `content.media.altText`/`title`). `post.build_post` does this.

Upload permissions: `w_member_social`, `w_organization_social`, `rw_ads`, or
`w_power_creators`. Image limits: < 36,152,320 px; JPG/GIF/PNG; GIF ≤ 250 frames.

**Legacy registerUpload (Assets API):**
`POST /v2/assets?action=registerUpload` with `registerUploadRequest` (recipes like
`urn:li:digitalmediaRecipe:feedshare-image`, `serviceRelationships`) → returned an
`uploadMechanism` URL + a `urn:li:digitalmediaAsset:…` → PUT bytes → reference the
asset URN in a UGC post. The Images/Videos APIs **replace** this; documented only
for reading old code.

---

## 5. Rate limits

Source: *Increasing Access* + CM Overview FAQ. Limits are **per-application** and
**per-member**, per rolling **24-hour** window.

- **`w_member_social` (free Share on LinkedIn):** LinkedIn publishes **no exact
  number**. Community-observed practice is ~150 member posts/day/app — treat as
  unofficial.
- **Community Management API — Development Tier (documented):** **500** calls/24h
  per app; **100** calls/24h per member; **BATCH_GET not allowed**; social-action
  webhooks disabled.
- **Community Management API — Standard Tier:** "No restrictions."
- Exceeding a limit → **HTTP 429 `TOO_MANY_REQUESTS`** ("reduce request frequency
  and retry after a delay"); back off exponentially. Limits reset on a rolling 24h
  basis.

Paid vs unpaid: no paid tier buys higher **organic** posting limits — higher
throughput = partner approval (Development → Standard), not payment. Keep fan-out
volume low; never run unattended bulk posting.

---

## 6. Scraping reality (be honest)

**LinkedIn has NO public read API for arbitrary profiles or posts.** Confirmed by
the scope structure: reading any member's posts needs **`r_member_social`**, which
is **closed and not requestable**; there is no general "search public
profiles/posts" API (the only profile-matching reads are SNAP/Sales, gated to
approved Sales Navigator partners).

### What you CAN read — your OWN org only (CM API + `rw_organization_admin`, admin role)
- `GET /rest/organizationalEntityShareStatistics?q=organizationalEntity&organizationalEntity=urn:li:organization:{id}`
  → `impressionCount`, `uniqueImpressionsCount`, `clickCount`, `likeCount`,
  `commentCount`, `shareCount`, `engagement`. Lifetime (omit `timeIntervals`) or
  time-bound. **Organic only; rolling 12-month window; org-scoped only.**
  (`scrape.org_share_statistics`.)
- Follower/page statistics, `socialActions` on your shares, your org's own posts via
  the author finder (`scrape.org_posts`) — all **only for orgs you administer**.
  **No competitor data.**

### Browser / cookie scraping — legal & account risk (don't ship this for clients)
- **LinkedIn User Agreement §8.2** prohibits members from: "Develop, support or use
  software, devices, scripts, robots or any other means or processes (such as
  crawlers, browser plugins and add-ons or any other technology) to scrape or copy
  the Services," and "Use bots or other unauthorized automated methods … to create,
  comment on, like, share, or re-share posts, or otherwise drive inauthentic
  engagement."
- **hiQ Labs v. LinkedIn:** the Ninth Circuit (2022-04-18) held scraping **public**
  data is not a **CFAA** crime; **but** in **Nov 2022** the district court granted
  LinkedIn **summary judgment on breach of contract** (scraping violated the User
  Agreement), and the parties **settled Dec 2022** — hiQ accepted a **permanent
  injunction**, agreed to **delete all scraped data/source code**, and paid
  **$500,000**. So: scraping public data may not be a federal *crime*, but it **is
  an enforceable breach of LinkedIn's contract**, and logged-in/automated activity
  risks **account bans**.

This is why `scrape.scrape_profile` is a deliberate `NotImplementedError` stub
pointing at the browser-driven tools rather than silently faking data or risking
the user's account:
- **`~/claude/chrome_auth/`** — pull `www.linkedin.com` cookies from the user's live
  Chrome (CDP or cookie DB), then GET LinkedIn's internal "Voyager" web-JSON
  endpoints with those cookies.
- **`~/claude/computer_control/`** — drive the LinkedIn web UI by keyboard (cmd+L
  navigate, cmd+F find), screencapture → read the page. Caveat: System Events
  coordinate clicks hit **native** UI only, so browser web content must be driven by
  keyboard, not coordinate clicks.

Wire either only behind explicit opt-in, with the ban risk surfaced. **There is no
compliant way to offer "read any public profile/post."**

---

## 7. Go-live — exact env vars and manual steps

Source: *3-legged OAuth flow* (2025-11-10), *Sign In with OIDC*. The package reads:

| Env var | Required | Value |
| --- | --- | --- |
| `LINKEDIN_ACCESS_TOKEN` | yes | 3-legged OAuth bearer token (60-day member token). |
| `LINKEDIN_AUTHOR_URN` | yes | `urn:li:person:{id}` (member) or `urn:li:organization:{id}` (Page). |
| `LINKEDIN_VERSION` | no | `LinkedIn-Version` stamp `YYYYMM` (default `202606`). |

(Optional helpers for the out-of-band OAuth run: `LINKEDIN_CLIENT_ID`,
`LINKEDIN_CLIENT_SECRET`, `LINKEDIN_REDIRECT_URI`, `LINKEDIN_REFRESH_TOKEN`. This
package does not run OAuth or auto-refresh — you mint the token elsewhere and set
the env vars.)

### Manual one-time human steps
1. **Create an app** at `https://www.linkedin.com/developers/apps/new`, associate a
   **verified Company Page**, note the **Client ID** + **Client Secret** (Auth tab).
2. **Add products** (Products tab): "Sign In with LinkedIn using OpenID Connect" +
   "Share on LinkedIn" (instant). For org posting/analytics, **request the Community
   Management API** and wait for review (gated — §1; use a new product-empty app).
3. **Add a redirect URL** (Auth tab) — absolute HTTPS. For quick Postman tests:
   `https://oauth.pstmn.io/v1/callback`.
4. **Run the 3-legged OAuth flow** (one time, browser) — or use the portal's **Token
   Generator** (`/developers/tools/oauth/token-generator`) for a quick manual token:
   - Authorize:
     `https://www.linkedin.com/oauth/v2/authorization?response_type=code&client_id={id}&redirect_uri={uri}&state={rnd}&scope=openid%20profile%20email%20w_member_social`
     (the `code` is valid **30 minutes**).
   - Exchange: `POST https://www.linkedin.com/oauth/v2/accessToken`
     (`application/x-www-form-urlencoded`: `grant_type=authorization_code`, `code`,
     `client_id`, `client_secret`, `redirect_uri`) → `access_token`, `expires_in`,
     `refresh_token`, `refresh_token_expires_in`, `scope`.
5. **Token lifetimes:** access token **60 days** (`expires_in = 5184000` s); refresh
   token **~365 days** — but **programmatic refresh tokens are partner-gated**, so
   most apps re-run the authorization flow (consent is silently bypassed if the
   member is still logged in). Requesting a **different scope** invalidates prior
   tokens for that member. Store ≥1000 chars.
6. **Get the author URN:** `GET https://api.linkedin.com/v2/userinfo` (Bearer) →
   `sub` → `LINKEDIN_AUTHOR_URN=urn:li:person:{sub}`. For a Page use the org's
   `urn:li:organization:{id}`.
7. **Export and verify:** `python3 -m linkedin_manager whoami` prints your name;
   `python3 -m linkedin_manager post --text "test" --json` creates the post and
   returns its URN.

---

## Realistic vs gated — summary

| Capability | Free tier? | Requirement |
| --- | --- | --- |
| Authenticate a user (OIDC) | ✅ | `openid profile email` |
| Post/comment/like as the **logged-in person** | ✅ | `w_member_social` |
| Upload media for a **person's** post | ✅ | `w_member_social` (write-only) |
| Post as a **Company Page** | ❌ gated | CM/Ads API + `w_organization_social` + admin role |
| Read **your own org's** posts/analytics | ❌ gated | CM API + `rw_organization_admin`, admin role, **own org only** |
| Read a **person's own** posts via API | ❌ unavailable | `r_member_social` is **closed** |
| Read **arbitrary** profiles/posts | ❌ no API | scraping = ToS breach + ban risk |
| Schedule posts natively | ❌ | no `SCHEDULED` state — schedule in your own backend |

Design baseline = **person-level posting + OIDC auth** (always available); **org
pages + analytics** = a premium path that lights up only after CM API approval.

---

## Sources
- LinkedIn / Microsoft Learn developer docs (`li-lms-2026-06`): *Getting Access*,
  *Increasing Access*, *Community Management Overview*, *Posts API*, *Images API*,
  *Share Statistics*, *Sign In with OpenID Connect*, *3-legged OAuth flow*,
  *Migrations*.
- LinkedIn Developer Portal (`developer.linkedin.com`) — products, app review,
  Token Generator, OAuth scopes.
- LinkedIn User Agreement §8.2 (`linkedin.com/legal/user-agreement`) — automation &
  scraping prohibition.
- *hiQ Labs, Inc. v. LinkedIn Corp.* — 9th Cir. 2022-04-18; district-court summary
  judgment Nov 2022; settlement Dec 2022 ($500k + injunction + data deletion).
