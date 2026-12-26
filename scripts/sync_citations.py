"""Refresh citation and project star badges from their public sources."""

from __future__ import annotations

from datetime import datetime
from html import unescape
from http.client import HTTPException
import json
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


PROFILE_URL = "https://scholar.google.co.jp/citations?user=s78gW7kAAAAJ&hl=en"
GITHUB_API = "https://api.github.com"
GITHUB_USER = "ZF-Utokyo"
CONTRIBUTED_PROJECT = "Adkid-Zephyr/anti-defensive-writing-Skill"
HOMEPAGE = Path(__file__).resolve().parents[1] / "index.html"


def read_citations(profile_html: str) -> int:
    table = re.search(
        r'<table\b[^>]*\bid="gsc_rsb_st"[^>]*>(.*?)</table>',
        profile_html,
        re.DOTALL,
    )
    if table is None:
        raise ValueError("Google Scholar citation statistics are unavailable.")

    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table.group(1), re.DOTALL):
        cells = [
            unescape(re.sub(r"<[^>]+>", "", cell)).strip()
            for cell in re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.DOTALL)
        ]
        if len(cells) >= 2 and cells[0] == "Citations":
            total = cells[1].replace(",", "")
            if re.fullmatch(r"[0-9]+", total):
                return int(total)
            break

    raise ValueError("Could not read the all-time citation count.")


def fetch_citations() -> int:
    request = Request(PROFILE_URL, headers={"User-Agent": "AcademicHomepageCitationCheck/1.0"})
    with urlopen(request, timeout=20) as response:
        return read_citations(response.read().decode("utf-8"))


def github_json(path: str) -> dict | list:
    request = Request(f"{GITHUB_API}{path}", headers={
        "User-Agent": "AcademicHomepageStatsCheck/1.0",
        "Accept": "application/vnd.github+json",
        "Cache-Control": "no-cache",
    })
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def repository_stars(repository: dict) -> int:
    if not isinstance(repository, dict) or repository.get("private") is not False:
        raise ValueError("GitHub did not return a public repository.")
    stars = repository.get("stargazers_count")
    if type(stars) is not int or stars < 0 or type(repository.get("id")) is not int:
        raise ValueError("GitHub returned incomplete repository statistics.")
    return stars


def fetch_project_stars() -> tuple[int, int]:
    project = github_json(f"/repos/{CONTRIBUTED_PROJECT}")
    contributed_stars = repository_stars(project)
    owned = {}
    page = 1
    while True:
        repositories = github_json(f"/users/{GITHUB_USER}/repos?type=owner&per_page=100&page={page}")
        if not isinstance(repositories, list):
            raise ValueError("GitHub did not return a list of owned repositories.")
        for repository in repositories:
            stars = repository_stars(repository)
            if repository["id"] != project["id"]:
                owned[repository["id"]] = stars
        if len(repositories) < 100:
            return sum(owned.values()), contributed_stars
        page += 1


def replace_badge(page: str, badge_name: str, replacements: list[tuple[str, str]]) -> str:
    badges = list(re.finditer(
        rf'<a\b[^>]*\bclass="profile-badge badge-{badge_name}"[^>]*>.*?</a>',
        page,
        re.DOTALL,
    ))
    if len(badges) != 1:
        raise ValueError(f"Expected exactly one {badge_name} badge.")

    badge = badges[0]
    updated = badge.group()
    for pattern, replacement in replacements:
        updated, count = re.subn(pattern, replacement, updated)
        if count != 1:
            raise ValueError(f"The {badge_name} badge markup has changed.")

    return page[:badge.start()] + updated + page[badge.end():]


def update_badge(page: str, citations: int, checked: str) -> str:
    amount = f"{citations:,}"
    replacements = [
        (r'aria-label="Citations [0-9,]+ on Google Scholar"',
         f'aria-label="Citations {amount} on Google Scholar"'),
        (r'title="Google Scholar citations checked [^"]+"',
         f'title="Google Scholar citations checked {checked}"'),
        (r'<span class="badge-value">[0-9,]+</span>',
         f'<span class="badge-value">{amount}</span>'),
    ]
    return replace_badge(page, "scholar", replacements)


def update_stars_badge(page: str, owned: int, contributed: int, checked: str) -> str:
    total = owned + contributed
    compact = f"{total / 1_000:.1f}k" if total >= 1_000 else str(total)
    project = CONTRIBUTED_PROJECT.split("/")[-1]
    replacements = [
        (r'aria-label="Project stars [0-9,]+ on GitHub"',
         f'aria-label="Project stars {total:,} on GitHub"'),
        (r'title="[0-9,]+ project stars [^"]+"',
         f'title="{total:,} project stars ({contributed:,} from {project} as a contributor '
         f'and {owned:,} from owned public repositories), checked {checked}"'),
        (r'<span class="badge-value">[0-9.,]+k?</span>',
         f'<span class="badge-value">{compact}</span>'),
    ]
    return replace_badge(page, "github", replacements)


def main() -> int:
    today = datetime.now(ZoneInfo("Asia/Dubai")).date()
    checked = f"{today:%b}. {today.day}, {today:%Y}"
    original = HOMEPAGE.read_text(encoding="utf-8")
    updated = original
    failures = 0
    try:
        citations = fetch_citations()
        updated = update_badge(updated, citations, checked)
        print(f"Google Scholar citations: {citations:,} (checked {checked})")
    except (OSError, HTTPException, ValueError) as error:
        failures += 1
        print(f"Google Scholar citation sync failed: {error}", file=sys.stderr)

    try:
        owned, contributed = fetch_project_stars()
        updated = update_stars_badge(updated, owned, contributed, checked)
        print(f"GitHub project stars: {owned + contributed:,} "
              f"({owned:,} owned, {contributed:,} contributed, checked {checked})")
    except (OSError, HTTPException, ValueError) as error:
        failures += 1
        print(f"GitHub project star sync failed: {error}", file=sys.stderr)

    if updated != original:
        HOMEPAGE.write_text(updated, encoding="utf-8")

    # Exit with 2 when the publisher can still deploy one verified badge.
    return {0: 0, 1: 2, 2: 1}[failures]


if __name__ == "__main__":
    raise SystemExit(main())
