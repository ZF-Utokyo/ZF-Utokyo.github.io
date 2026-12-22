"""Refresh the homepage citation badge from its public Google Scholar profile."""

from datetime import datetime
from html import unescape
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


PROFILE_URL = "https://scholar.google.co.jp/citations?user=s78gW7kAAAAJ&hl=en"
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


def update_badge(page: str, citations: int, checked: str) -> str:
    badges = list(re.finditer(
        r'<a\b[^>]*\bclass="profile-badge badge-scholar"[^>]*>.*?</a>',
        page,
        re.DOTALL,
    ))
    if len(badges) != 1:
        raise ValueError("Expected exactly one Google Scholar badge.")

    badge = badges[0]
    updated = badge.group()
    amount = f"{citations:,}"
    replacements = [
        (r'aria-label="Citations [0-9,]+ on Google Scholar"',
         f'aria-label="Citations {amount} on Google Scholar"'),
        (r'title="Google Scholar citations checked [^"]+"',
         f'title="Google Scholar citations checked {checked}"'),
        (r'<span class="badge-value">[0-9,]+</span>',
         f'<span class="badge-value">{amount}</span>'),
    ]
    for pattern, replacement in replacements:
        updated, count = re.subn(pattern, replacement, updated)
        if count != 1:
            raise ValueError("The citation badge markup has changed.")

    return page[:badge.start()] + updated + page[badge.end():]


def main() -> None:
    request = Request(PROFILE_URL, headers={"User-Agent": "AcademicHomepageCitationCheck/1.0"})
    with urlopen(request, timeout=20) as response:
        citations = read_citations(response.read().decode("utf-8"))

    today = datetime.now(ZoneInfo("Asia/Dubai")).date()
    checked = f"{today:%b}. {today.day}, {today:%Y}"
    original = HOMEPAGE.read_text(encoding="utf-8")
    updated = update_badge(original, citations, checked)
    if updated != original:
        HOMEPAGE.write_text(updated, encoding="utf-8")

    print(f"Google Scholar citations: {citations:,} (checked {checked})")


if __name__ == "__main__":
    try:
        main()
    except (HTTPError, URLError, TimeoutError, ValueError) as error:
        print(f"::error::Google Scholar citation sync failed: {error}")
        raise SystemExit(1) from error
