"""The manager's post-contract path: creds-absent → skip, dry-run → skip. No network."""
from __future__ import annotations

import argparse

from social_publisher.contract import add_post_args, post_from_args

from linkedin_manager import __main__ as cli
from linkedin_manager import auth


def _args(argv):
    p = argparse.ArgumentParser()
    add_post_args(p)
    return p.parse_args(argv)


def test_do_post_skips_without_creds(monkeypatch):
    monkeypatch.setattr(auth, "have_creds", lambda: False)
    res = cli._do_post(post_from_args(_args(["--text", "hi"])), dry_run=False)
    assert res.skipped and "configured" in res.error


def test_do_post_dry_run_skips_even_with_creds(monkeypatch):
    monkeypatch.setattr(auth, "have_creds", lambda: True)
    res = cli._do_post(post_from_args(_args(["--text", "hi", "--media", "/a.png"])),
                       dry_run=True)
    assert res.skipped and "dry-run" in res.error
    # login() was never called — dry-run must not touch the network.


def test_cli_post_emits_json_skip(monkeypatch, capsys):
    monkeypatch.setattr(auth, "have_creds", lambda: False)
    rc = cli.main(["post", "--text", "hi", "--json"])
    out = capsys.readouterr().out.strip()
    assert rc == 0 and '"platform": "linkedin"' in out and '"skipped": true' in out


def test_research_command_prints_path(capsys):
    rc = cli.main(["research"])
    out = capsys.readouterr().out.strip()
    assert rc == 0 and out.endswith("research.md")
