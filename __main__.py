"""linkedin_manager CLI. `python3 -m linkedin_manager <subcommand>`.

    post      — the social_publisher contract entry point (fan-out target)
    scrape    — org analytics / own posts (API), or profile stub (browser-only)
    whoami    — verify the token resolves via OpenID /v2/userinfo
    research  — print where research.md lives (API tiers, scopes, go-live steps)

`post` reuses social_publisher.contract so it speaks the fan-out protocol
exactly; the rest are LinkedIn-native conveniences. LinkedIn is GATED: with no
creds set, `post` skips cleanly (see MANAGER_SPEC "Working vs gated").
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from social_publisher.contract import add_post_args, run_post
from social_publisher.model import Post, PostResult

from . import auth, post as post_mod, scrape

PLATFORM = "linkedin"
RESEARCH = Path(__file__).resolve().parent / "research.md"


def _do_post(post: Post, dry_run: bool) -> PostResult:
    if not auth.have_creds():
        return PostResult.skip(PLATFORM, "no LINKEDIN_ACCESS_TOKEN/LINKEDIN_AUTHOR_URN configured")
    if dry_run:
        n = len(post.media)
        return PostResult.skip(PLATFORM, f"dry-run: would post {len(post.text)} chars, {n} media")
    session = auth.login()
    urn, url = post_mod.create_post(session, post.text, media=post.media,
                                    link=post.link, title=post.title)
    return PostResult.ok_result(PLATFORM, urn, url)


def _cmd_scrape(args: argparse.Namespace) -> int:
    if args.profile:
        # Deliberately unsupported by API — raises with a helpful pointer.
        rows = scrape.scrape_profile(args.profile)
        _print_json(rows, args.json)
        return 0
    session = auth.login()
    if args.posts:
        rows = scrape.org_posts(session, args.org, count=args.limit)
        _print_json(rows, args.json)
    else:
        _print_json(scrape.org_share_statistics(session, args.org), args.json)
    return 0


def _cmd_whoami(args: argparse.Namespace) -> int:
    if not auth.have_creds():
        print("no creds (set LINKEDIN_ACCESS_TOKEN + LINKEDIN_AUTHOR_URN)", file=sys.stderr)
        return 1
    info = auth.whoami(auth.login())
    print(f"{info.get('name', '?')}  sub={info.get('sub', '?')}  {info.get('email', '')}")
    return 0


def _cmd_research(args: argparse.Namespace) -> int:
    print(RESEARCH)
    return 0 if RESEARCH.exists() else 1


def _print_json(obj, as_json: bool) -> None:
    if as_json:
        print(json.dumps(obj, indent=2))
    else:
        print(obj)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="linkedin_manager")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("post", help="post (social_publisher contract)")
    add_post_args(sp)
    sp.set_defaults(func=lambda a: run_post(PLATFORM, a, _do_post))

    sp = sub.add_parser("scrape", help="org analytics/posts (API) or profile (stub)")
    sp.add_argument("--org", default="", help="organization URN (default: author URN)")
    sp.add_argument("--posts", action="store_true", help="list your org's recent posts")
    sp.add_argument("--profile", default="", help="arbitrary profile (raises: browser-only)")
    sp.add_argument("--limit", type=int, default=10)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=_cmd_scrape)

    sp = sub.add_parser("whoami", help="verify token via OpenID userinfo")
    sp.set_defaults(func=_cmd_whoami)

    sp = sub.add_parser("research", help="print where research.md lives")
    sp.set_defaults(func=_cmd_research)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
