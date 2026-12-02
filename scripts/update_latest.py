#!/usr/bin/env python3
"""Rewrites the "Latest on GitHub" block in README.md.

Lists the most recently pushed public repositories, newest first.
Run by .github/workflows/update-latest.yml; needs nothing but Python.
"""
import datetime
import json
import os
import re
import sys
import urllib.request

USER = os.environ.get("GH_USER", "srisesha24")
README = os.environ.get("README_PATH", "README.md")
MAX_REPOS = 5
START, END = "<!-- LATEST:START -->", "<!-- LATEST:END -->"
# The profile repo and the portfolio site would always be "latest", so leave them out.
SKIP = {USER.lower(), f"{USER.lower()}.github.io"}


def fetch_repos():
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-updater"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"https://api.github.com/users/{USER}/repos?sort=pushed&per_page=50&type=owner"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as res:
        return json.load(res)


def parse_date(iso):
    return datetime.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")


def pick(repos):
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    chosen = []
    for repo in repos:
        pushed = parse_date(repo["pushed_at"])
        stale = not repo.get("description") and (now - pushed).days > 365
        if repo.get("fork") or repo.get("archived") or repo.get("private") or stale:
            continue
        if repo["name"].lower() in SKIP:
            continue
        chosen.append(repo)
    chosen.sort(key=lambda r: r["pushed_at"], reverse=True)
    return chosen[:MAX_REPOS]


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ").strip()


def build_table(repos):
    rows = ["| Project | What it is | Updated |", "|---|---|---|"]
    for repo in repos:
        description = cell((repo.get("description") or "A new project. Description coming soon.").strip('"“”'))
        extras = []
        if repo.get("language"):
            extras.append(f"`{repo['language']}`")
        homepage = repo.get("homepage") or ""
        if homepage.startswith("http"):
            extras.append(f"[Live demo]({homepage})")
        if extras:
            description += "<br/>" + " · ".join(extras)
        pushed = parse_date(repo["pushed_at"])
        updated = f"{pushed.day} {pushed.strftime('%b %Y')}"
        rows.append(f"| **[{cell(repo['name'])}]({repo['html_url']})** | {description} | {updated} |")
    return "\n".join(rows)


def main():
    repos = pick(fetch_repos())
    if not repos:
        print("No repositories to list; leaving README unchanged.")
        return 0
    with open(README, encoding="utf-8") as f:
        text = f.read()
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        print(f"Markers {START} / {END} not found in {README}.", file=sys.stderr)
        return 1
    block = f"{START}\n{build_table(repos)}\n{END}"
    updated = pattern.sub(lambda _: block, text)
    if updated == text:
        print("README already up to date.")
        return 0
    with open(README, "w", encoding="utf-8") as f:
        f.write(updated)
    print(f"README updated with {len(repos)} repositories.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
