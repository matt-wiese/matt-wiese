#!/usr/bin/env python3
"""Refresh the generated parts of this GitHub profile.

What it does:
  1. Reads settings from profile.toml.
  2. Draws the header banner (assets/header-dark.svg, assets/header-light.svg).
  3. Asks the GitHub GraphQL API for your last 12 months of activity and draws
     the stats card (stats-dark.svg, stats-light.svg) into --out.
  4. Reads the featured project's README, ADRs and merged pull requests and
     rewrites the README.md section between <!-- BEGIN:featured --> and
     <!-- END:featured -->. Nothing outside the markers is ever touched.

Files are only written when their content changes, and nothing in the README
depends on the clock, so the scheduled workflow commits only real changes.
Each part fails on its own: if the API is down, the previous README section and
cards stay as they were, and the script exits 1 so the workflow run shows red.

Only the Python standard library is used: no pip install, nothing to pin.

Usage:
    GITHUB_TOKEN=$(gh auth token) python3 scripts/refresh.py   # live data
    python3 scripts/refresh.py --offline       # banner only, no network
    python3 scripts/refresh.py --fixture tests/fixtures/sample.json --out build
    python3 scripts/refresh.py --check         # CI: fail if committed files are stale
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import re
import sys
import time
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parent.parent
GRAPHQL_URL = "https://api.github.com/graphql"
USER_AGENT = "profile-refresh (+https://github.com/matt-wiese/matt-wiese)"

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

# Ginkgo gold on a dark slate, and the same family on warm paper.
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0f141a", "bg2": "#18202a", "border": "#2a3340",
        "text": "#e6edf3", "muted": "#9aa4b1", "accent": "#e8b84a",
        "leaf_hi": "#f5d473", "leaf_lo": "#c98a16", "vein": "#7a5208",
        "stem": "#8a6a2e", "grain": "#e8b84a",
        "chip_bg": "#1b232d", "chip_border": "#34404e", "chip_text": "#d7dee6",
        "bar": "#e8b84a", "track": "#222b36", "other_lang": "#6e7681",
    },
    "light": {
        "bg": "#fffcf5", "bg2": "#f5eddd", "border": "#e4d8c2",
        "text": "#1f2328", "muted": "#59636e", "accent": "#9a6700",
        "leaf_hi": "#f2c94c", "leaf_lo": "#c4860c", "vein": "#8a5a00",
        "stem": "#9c7a3c", "grain": "#8a5f22",
        "chip_bg": "#ffffff", "chip_border": "#ddd0b8", "chip_text": "#3b434c",
        "bar": "#c98f0f", "track": "#efe6d4", "other_lang": "#afb8c1",
    },
}


# --------------------------------------------------------------------------- #
# Logging (GitHub Actions turns ::warning:: and ::error:: lines into annotations)
# --------------------------------------------------------------------------- #

IN_ACTIONS = os.environ.get("GITHUB_ACTIONS") == "true"


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def warn(msg: str) -> None:
    log(f"::warning::{msg}" if IN_ACTIONS else f"warning: {msg}")


def error(msg: str) -> None:
    log(f"::error::{msg}" if IN_ACTIONS else f"error: {msg}")


# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #

@dataclass
class Config:
    login: str
    name: str
    timezone: str = "UTC"
    eyebrow: str = ""
    tagline: list[str] = field(default_factory=list)
    chips: list[str] = field(default_factory=list)
    featured_repo: str = ""
    adr_path: str = "docs/adr"
    ci_workflow: str = ""
    adrs_to_show: int = 3
    pull_requests_to_show: int = 3
    show_description: bool = False
    languages_to_show: int = 5
    exclude_languages: list[str] = field(default_factory=list)
    exclude_repos: list[str] = field(default_factory=list)
    include_archived: bool = False

    @property
    def tz(self) -> dt.tzinfo:
        try:
            return ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            warn(f"Unknown timezone {self.timezone!r}; using UTC.")
            return dt.timezone.utc


def load_config(path: Path) -> Config:
    with path.open("rb") as f:
        raw = tomllib.load(f)
    profile = raw.get("profile", {})
    banner = raw.get("banner", {})
    featured = raw.get("featured", {})
    stats = raw.get("stats", {})
    if not profile.get("login"):
        raise ValueError(f"{path}: [profile] login is required")
    tagline = banner.get("tagline", [])
    if isinstance(tagline, str):
        tagline = [tagline]
    if len(tagline) > 2:
        raise ValueError(f"{path}: [banner] tagline has room for two lines at most")
    if featured.get("repo") and featured["repo"].count("/") != 1:
        raise ValueError(f"{path}: [featured] repo must look like owner/name")
    return Config(
        login=profile["login"],
        name=profile.get("name", profile["login"]),
        timezone=profile.get("timezone", "UTC"),
        eyebrow=banner.get("eyebrow", ""),
        tagline=list(tagline),
        chips=list(banner.get("chips", [])),
        featured_repo=featured.get("repo", ""),
        adr_path=featured.get("adr_path", "docs/adr").strip("/"),
        ci_workflow=featured.get("ci_workflow", ""),
        adrs_to_show=int(featured.get("adrs_to_show", 3)),
        pull_requests_to_show=int(featured.get("pull_requests_to_show", 3)),
        show_description=bool(featured.get("show_description", False)),
        languages_to_show=int(stats.get("languages_to_show", 5)),
        exclude_languages=list(stats.get("exclude_languages", [])),
        exclude_repos=list(stats.get("exclude_repos", [])),
        include_archived=bool(stats.get("include_archived", False)),
    )


# --------------------------------------------------------------------------- #
# GitHub API
# --------------------------------------------------------------------------- #

class GitHubError(RuntimeError):
    pass


Opener = Callable[..., Any]


def graphql(query: str, variables: dict, token: str, *, attempts: int = 4,
            timeout: float = 30, opener: Opener = urllib.request.urlopen,
            sleep: Callable[[float], None] = time.sleep) -> dict:
    """POST a GraphQL query, retrying transient failures with backoff."""
    body = json.dumps({"query": query, "variables": variables}).encode()
    last = ""
    for attempt in range(1, attempts + 1):
        req = urllib.request.Request(GRAPHQL_URL, data=body, method="POST", headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        })
        retry_after = 0.0
        try:
            with opener(req, timeout=timeout) as resp:
                payload = json.load(resp)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            last = f"HTTP {e.code}: {detail}"
            limited = e.code == 429 or (e.code == 403 and "rate limit" in detail.lower())
            if e.code in (401, 404) or (e.code == 403 and not limited):
                raise GitHubError(last) from e  # Bad token or no access: retrying won't help.
            retry_after = float(e.headers.get("Retry-After") or 0) if e.headers else 0.0
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last = f"{type(e).__name__}: {e}"
        else:
            errors = payload.get("errors")
            if not errors:
                return payload["data"]
            last = "; ".join(err.get("message", "?") for err in errors)
            if any(err.get("type") in ("NOT_FOUND", "FORBIDDEN") for err in errors):
                raise GitHubError(last)
        if attempt < attempts:
            delay = min(max(retry_after, 2 ** attempt), 60)
            warn(f"GitHub API attempt {attempt} failed ({last}); retrying in {delay:.0f}s")
            sleep(delay)
    raise GitHubError(f"gave up after {attempts} attempts: {last}")


USER_QUERY = """
query Profile($login: String!, $from: DateTime!, $to: DateTime!, $cursor: String) {
  user(login: $login) {
    login
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, privacy: PUBLIC,
                 isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        isArchived
        stargazerCount
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

FEATURED_QUERY = """
query Featured($owner: String!, $name: String!, $adrs: String!) {
  repository(owner: $owner, name: $name) {
    name
    url
    description
    homepageUrl
    defaultBranchRef { name }
    readme: object(expression: "HEAD:README.md") { ... on Blob { text } }
    adrs: object(expression: $adrs) {
      ... on Tree { entries { name path object { ... on Blob { text } } } }
    }
    pullRequests(states: MERGED, first: 20, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { number title url mergedAt }
    }
  }
}
"""


def fetch_user(cfg: Config, token: str, now: dt.datetime, **kw: Any) -> dict:
    """The user's activity window plus every public repo (paginated)."""
    variables = {
        "login": cfg.login,
        "to": now.astimezone(dt.timezone.utc).isoformat(),
        # The API allows a window of at most one year.
        "from": (now - dt.timedelta(days=364)).astimezone(dt.timezone.utc).isoformat(),
        "cursor": None,
    }
    repos: list[dict] = []
    for _ in range(20):  # 2,000 repos is plenty; guards against a runaway loop.
        data = graphql(USER_QUERY, variables, token, **kw)
        user = data.get("user")
        if user is None:
            raise GitHubError(f"user {cfg.login!r} not found")
        page = user["repositories"]
        repos.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            user["repositories"] = {"nodes": repos}
            return user
        variables["cursor"] = page["pageInfo"]["endCursor"]
    raise GitHubError("too many pages of repositories")


def fetch_featured(cfg: Config, token: str, **kw: Any) -> dict:
    owner, name = cfg.featured_repo.split("/")
    data = graphql(FEATURED_QUERY, {"owner": owner, "name": name,
                                    "adrs": f"HEAD:{cfg.adr_path}"}, token, **kw)
    if data.get("repository") is None:
        raise GitHubError(f"repository {cfg.featured_repo!r} not found")
    return data["repository"]


# --------------------------------------------------------------------------- #
# Turning API data into what the profile shows
# --------------------------------------------------------------------------- #

@dataclass
class Language:
    name: str
    color: str
    share: float  # 0..1


@dataclass
class Activity:
    as_of: dt.date
    total: int
    commits: int
    pull_requests: int
    reviews: int
    issues: int
    private: int
    stars: int
    current_streak: int
    longest_streak: int
    weeks: list[tuple[dt.date, int]]  # (first day of week, contributions)
    languages: list[Language]


def streaks(days: list[tuple[dt.date, int]]) -> tuple[int, int]:
    """(current, longest) runs of days with at least one contribution.

    The last day is "today" and isn't over yet, so a zero there doesn't break
    the current streak.
    """
    longest = run = 0
    for _, count in days:
        run = run + 1 if count > 0 else 0
        longest = max(longest, run)
    current = 0
    tail = days[:-1] if days and days[-1][1] == 0 else days
    for _, count in reversed(tail):
        if count == 0:
            break
        current += 1
    return current, longest


def summarize_languages(repos: list[dict], cfg: Config) -> list[Language]:
    sizes: dict[str, int] = {}
    colors: dict[str, str] = {}
    excluded_langs = {name.lower() for name in cfg.exclude_languages}
    excluded_repos = {name.lower() for name in cfg.exclude_repos}
    for repo in repos:
        if repo["name"].lower() in excluded_repos:
            continue
        if repo.get("isArchived") and not cfg.include_archived:
            continue
        for edge in repo["languages"]["edges"]:
            lang = edge["node"]["name"]
            if lang.lower() in excluded_langs:
                continue
            sizes[lang] = sizes.get(lang, 0) + edge["size"]
            colors[lang] = edge["node"].get("color") or "#8b949e"
    total = sum(sizes.values())
    if not total:
        return []
    ranked = sorted(sizes.items(), key=lambda kv: (-kv[1], kv[0]))
    top = [Language(n, colors[n], s / total) for n, s in ranked[:cfg.languages_to_show]]
    rest = sum(s for _, s in ranked[cfg.languages_to_show:])
    if rest:
        top.append(Language("Other", "", rest / total))
    return top


def summarize_activity(user: dict, cfg: Config) -> Activity:
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days: list[tuple[dt.date, int]] = []
    weeks: list[tuple[dt.date, int]] = []
    for week in cal["weeks"]:
        week_days = [(dt.date.fromisoformat(d["date"]), d["contributionCount"])
                     for d in week["contributionDays"]]
        if not week_days:
            continue
        days.extend(week_days)
        weeks.append((week_days[0][0], sum(c for _, c in week_days)))
    days.sort()
    current, longest = streaks(days)
    repos = user["repositories"]["nodes"]
    return Activity(
        as_of=days[-1][0] if days else dt.date.today(),
        total=cal["totalContributions"],
        commits=cc["totalCommitContributions"],
        pull_requests=cc["totalPullRequestContributions"],
        reviews=cc["totalPullRequestReviewContributions"],
        issues=cc["totalIssueContributions"],
        private=cc.get("restrictedContributionsCount", 0),
        stars=sum(r["stargazerCount"] for r in repos
                  if r["name"].lower() not in {n.lower() for n in cfg.exclude_repos}),
        current_streak=current,
        longest_streak=longest,
        weeks=weeks,
        languages=summarize_languages(repos, cfg),
    )


@dataclass
class Milestone:
    done: bool
    title: str
    detail: str


@dataclass
class Decision:
    number: str
    title: str
    status: str
    date: str
    url: str


@dataclass
class Merged:
    number: int
    title: str
    url: str
    merged: dt.datetime


@dataclass
class Featured:
    title: str
    url: str
    description: str
    homepage: str
    status: str
    roadmap: list[Milestone]
    decisions: list[Decision]
    merged: list[Merged]
    ci_badge: str  # workflow file name, or "" for no badge
    show_description: bool = False


def _section(markdown: str, heading: str) -> str:
    """Body of a '## heading' section, up to the next heading of level 1 or 2."""
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^#{{1,2}}\s|\Z)",
                  markdown, re.M | re.S)
    return m.group(1) if m else ""


def parse_roadmap(markdown: str) -> list[Milestone]:
    items = []
    for m in re.finditer(r"^\s*[-*]\s+\[([ xX])\]\s+(.*)$", _section(markdown, "Roadmap"), re.M):
        done, text = m.group(1).lower() == "x", m.group(2).strip()
        bold = re.match(r"\*\*(.+?)\*\*\s*(.*)", text)
        if bold:
            items.append(Milestone(done, bold.group(1).strip().rstrip(".:"), bold.group(2).strip()))
        else:
            items.append(Milestone(done, text, ""))
    return items


def parse_status(markdown: str) -> str:
    m = re.search(r"^>\s*\*\*Status:\*\*\s*(.+)$", markdown, re.M)
    return m.group(1).strip() if m else ""


def parse_title(markdown: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+?)\s*#*\s*$", markdown, re.M)
    return m.group(1).strip() if m else fallback


def parse_adrs(entries: list[dict], repo_url: str, branch: str) -> list[Decision]:
    decisions = []
    for entry in entries or []:
        m = re.match(r"^(\d{3,5})-.+\.md$", entry["name"])
        text = (entry.get("object") or {}).get("text")
        if not m or text is None:
            continue
        head = re.search(r"^#\s+(?:\d+[.:]?\s+)?(.+?)\s*$", text, re.M)
        status = re.search(r"^\s*[-*]\s+\*\*Status:\*\*\s*(.+?)\s*$", text, re.M)
        date = re.search(r"^\s*[-*]\s+\*\*Date:\*\*\s*(\d{4}-\d{2}-\d{2})", text, re.M)
        decisions.append(Decision(
            number=m.group(1),
            title=head.group(1) if head else entry["name"],
            status=status.group(1) if status else "",
            date=date.group(1) if date else "",
            url=f"{repo_url}/blob/{branch}/{entry['path']}",
        ))
    decisions.sort(key=lambda d: int(d.number), reverse=True)
    return decisions


def summarize_featured(repo: dict, cfg: Config) -> Featured:
    readme = (repo.get("readme") or {}).get("text") or ""
    branch = (repo.get("defaultBranchRef") or {}).get("name") or "main"
    merged = []
    for pr in repo["pullRequests"]["nodes"]:
        if pr.get("mergedAt"):
            when = dt.datetime.fromisoformat(pr["mergedAt"].replace("Z", "+00:00"))
            merged.append(Merged(pr["number"], pr["title"], pr["url"], when))
    merged.sort(key=lambda p: p.merged, reverse=True)
    return Featured(
        title=parse_title(readme, repo["name"]),
        url=repo["url"],
        description=repo.get("description") or "",
        homepage=repo.get("homepageUrl") or "",
        status=parse_status(readme),
        roadmap=parse_roadmap(readme),
        decisions=parse_adrs((repo.get("adrs") or {}).get("entries", []),
                             repo["url"], branch)[:cfg.adrs_to_show],
        merged=merged[:cfg.pull_requests_to_show],
        ci_badge=cfg.ci_workflow,
        show_description=cfg.show_description,
    )


# --------------------------------------------------------------------------- #
# Markdown
# --------------------------------------------------------------------------- #

def md_text(s: str) -> str:
    """Escape text from elsewhere so it can't break links, tables or markers."""
    s = s.replace("<!--", "&lt;!--").replace("-->", "--&gt;")
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", s)


def md_passthrough(s: str) -> str:
    """Markdown written by you in the featured repo: keep it, but never let it
    open or close an HTML comment (which would swallow the END marker)."""
    return s.replace("<!--", "&lt;!--").replace("-->", "--&gt;")


def short_date(d: dt.date) -> str:
    return f"{d:%b} {d.day}, {d.year}"


def render_featured_md(f: Featured, tz: dt.tzinfo) -> str:
    heading = f"### Now building: [{md_text(f.title)}]({f.url})"
    if f.ci_badge:
        wf = f"{f.url}/actions/workflows/{f.ci_badge}"
        heading += f" [![CI]({wf}/badge.svg)]({wf})"
    out = [heading, ""]
    if f.description and f.show_description:
        line = md_text(f.description)
        if f.homepage:
            host = re.sub(r"^https?://(www\.)?", "", f.homepage).rstrip("/")
            line += f" · [{md_text(host)}]({f.homepage})"
        out += [line, ""]
    if f.status:
        out += [f"> **Status:** {md_passthrough(f.status)}", ""]
    if f.roadmap:
        done = sum(m.done for m in f.roadmap)
        total = len(f.roadmap)
        out += [f"**Roadmap** · {done} of {total} milestones done", ""]
        for m in f.roadmap:
            detail = f" {md_passthrough(m.detail)}" if m.detail else ""
            out.append(f"- [{'x' if m.done else ' '}] **{md_passthrough(m.title)}.**{detail}")
        out.append("")
    if f.decisions or f.merged:
        cells = []
        if f.decisions:
            rows = []
            for d in f.decisions:
                meta = " · ".join(x for x in (
                    d.status, short_date(dt.date.fromisoformat(d.date)) if d.date else "") if x)
                rows.append(f"- [ADR {d.number}: {md_text(d.title)}]({d.url})"
                            + (f"<br><sub>{md_text(meta)}</sub>" if meta else ""))
            cells.append(("Latest decisions", rows))
        if f.merged:
            rows = [f"- [#{p.number} {md_text(p.title)}]({p.url})"
                    f"<br><sub>merged {short_date(p.merged.astimezone(tz).date())}</sub>"
                    for p in f.merged]
            cells.append(("Recently merged", rows))
        width = 100 // len(cells)
        out += ["<table>", "<tr>"]
        for heading, rows in cells:
            out += [f'<td valign="top" width="{width}%">', "", f"**{heading}**", "",
                    *rows, "", "</td>"]
        out += ["</tr>", "</table>", ""]
    return "\n".join(out).strip() + "\n"


def replace_section(text: str, name: str, body: str) -> str:
    begin, end = f"<!-- BEGIN:{name} -->", f"<!-- END:{name} -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError(f"README.md needs exactly one {begin} and one {end}")
    i, j = text.index(begin) + len(begin), text.index(end)
    if i > j:
        raise ValueError(f"{end} comes before {begin} in README.md")
    return f"{text[:i]}\n\n{body.strip()}\n\n{text[j:]}"


# --------------------------------------------------------------------------- #
# SVG helpers
# --------------------------------------------------------------------------- #

def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def fmt(x: float) -> str:
    """Short, stable number formatting so output is byte-for-byte reproducible."""
    s = f"{x:.1f}"
    return "0" if s in ("-0.0", "0.0") else s.removesuffix(".0")


def truncate(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


# --------------------------------------------------------------------------- #
# Stats card
# --------------------------------------------------------------------------- #

CARD_W, CARD_H, PAD = 840, 306, 28


def render_stats_svg(a: Activity, theme: str) -> str:
    t = THEMES[theme]
    p: list[str] = []
    add = p.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" '
        f'viewBox="0 0 {CARD_W} {CARD_H}" role="img" aria-labelledby="title desc">')
    add('<title id="title">GitHub activity, last 12 months</title>')
    add(f'<desc id="desc">{a.total:,} contributions: {a.commits:,} commits, '
        f'{a.pull_requests:,} pull requests, {a.reviews:,} reviews, {a.issues:,} issues. '
        f'Current streak {a.current_streak} days, longest {a.longest_streak} days.</desc>')
    add("<style>"
        f".s{{font-family:{SANS};font-variant-numeric:tabular-nums}}"
        f".m{{font-family:{MONO}}}"
        "</style>")
    add(f'<rect x="0.5" y="0.5" width="{CARD_W - 1}" height="{CARD_H - 1}" rx="12" '
        f'fill="{t["bg"]}" stroke="{t["border"]}"/>')

    # Header
    add(f'<text class="m" x="{PAD}" y="38" font-size="12" letter-spacing="1.2" '
        f'fill="{t["muted"]}">LAST 12 MONTHS ON GITHUB</text>')
    add(f'<text class="s" x="{CARD_W - PAD}" y="38" font-size="12" text-anchor="end" '
        f'fill="{t["muted"]}">as of {esc(short_date(a.as_of))}</text>')

    # Left: the headline number and streaks
    add(f'<text class="s" x="{PAD}" y="98" font-size="42" font-weight="700" '
        f'fill="{t["accent"]}">{a.total:,}</text>')
    sub = "contributions" + (f" (incl. {a.private:,} private)" if a.private else "")
    add(f'<text class="s" x="{PAD}" y="121" font-size="14" fill="{t["muted"]}">{esc(sub)}</text>')
    streak = f"{a.current_streak}-day streak" if a.current_streak else "No current streak"
    add(f'<text class="s" x="{PAD}" y="158" font-size="16" font-weight="600" '
        f'style="font-variant-numeric:normal" fill="{t["text"]}">{streak}</text>')
    add(f'<text class="s" x="{PAD}" y="180" font-size="13" fill="{t["muted"]}">'
        f'longest: {a.longest_streak} {"day" if a.longest_streak == 1 else "days"}</text>')

    # Middle: counts
    rows = [("Commits", a.commits), ("Pull requests", a.pull_requests),
            ("PR reviews", a.reviews), ("Issues", a.issues), ("Stars earned", a.stars)]
    x0, x1 = 262, 462
    for i, (label, value) in enumerate(rows):
        y = 76 + i * 26
        add(f'<text class="s" x="{x0}" y="{y}" font-size="14" fill="{t["muted"]}">{label}</text>')
        add(f'<text class="s" x="{x1}" y="{y}" font-size="14" font-weight="600" '
            f'text-anchor="end" fill="{t["text"]}">{value:,}</text>')

    add(f'<line x1="487" y1="58" x2="487" y2="186" stroke="{t["border"]}"/>')

    # Right: languages
    lx, lw = 512, CARD_W - PAD - 512
    add(f'<text class="s" x="{lx}" y="76" font-size="14" fill="{t["muted"]}">Top languages</text>')
    if a.languages:
        add(f'<clipPath id="bar"><rect x="{lx}" y="88" width="{lw}" height="10" rx="5"/></clipPath>')
        add('<g clip-path="url(#bar)">')
        x = float(lx)
        for lang in a.languages:
            w = lw * lang.share
            color = lang.color or t["other_lang"]
            add(f'<rect x="{fmt(x)}" y="88" width="{fmt(w + 0.5)}" height="10" fill="{color}"/>')
            x += w
        add("</g>")
        col_w = lw / 2
        for i, lang in enumerate(a.languages[:6]):
            cx = lx + (i % 2) * col_w
            cy = 128 + (i // 2) * 26
            color = lang.color or t["other_lang"]
            add(f'<circle cx="{fmt(cx + 5)}" cy="{cy - 4.5}" r="5" fill="{color}"/>')
            add(f'<text class="s" x="{fmt(cx + 17)}" y="{cy}" font-size="13" '
                f'fill="{t["text"]}">{esc(truncate(lang.name, 11))}</text>')
            add(f'<text class="s" x="{fmt(cx + col_w - 8)}" y="{cy}" font-size="13" '
                f'text-anchor="end" fill="{t["muted"]}">{lang.share * 100:.1f}%</text>')
    else:
        add(f'<text class="s" x="{lx}" y="128" font-size="13" fill="{t["muted"]}">'
            "No language data yet</text>")

    # Bottom: one bar per week
    add(f'<line x1="{PAD}" y1="204" x2="{CARD_W - PAD}" y2="204" stroke="{t["border"]}"/>')
    add(f'<text class="s" x="{PAD}" y="230" font-size="12" fill="{t["muted"]}">'
        "Contributions per week</text>")
    if a.weeks:
        n = len(a.weeks)
        span = CARD_W - 2 * PAD
        step = span / n
        bw = max(step - 3.5, 2)
        top, base = 240, 276
        peak = max(c for _, c in a.weeks) or 1
        # Label each month where it starts. The first, partial week gets a label
        # only if the next month doesn't start right after it.
        starts = [i for i in range(1, n) if a.weeks[i][0].month != a.weeks[i - 1][0].month]
        if not starts or starts[0] >= 3:
            starts.insert(0, 0)
        for i, (start, count) in enumerate(a.weeks):
            x = PAD + i * step
            h = max((base - top) * count / peak, 2.5)
            if count:
                opacity = 0.35 + 0.65 * count / peak
                add(f'<rect x="{fmt(x)}" y="{fmt(base - h)}" width="{fmt(bw)}" height="{fmt(h)}" '
                    f'rx="1.5" fill="{t["bar"]}" fill-opacity="{opacity:.2f}"/>')
            else:
                add(f'<rect x="{fmt(x)}" y="{fmt(base - h)}" width="{fmt(bw)}" height="{fmt(h)}" '
                    f'rx="1.25" fill="{t["track"]}"/>')
            if i in starts:
                label = start + dt.timedelta(days=6) if i == 0 else start
                add(f'<text class="s" x="{fmt(x)}" y="294" font-size="11" '
                    f'fill="{t["muted"]}">{label:%b}</text>')
    add("</svg>")
    return "\n".join(p) + "\n"


# --------------------------------------------------------------------------- #
# Header banner
# --------------------------------------------------------------------------- #

BANNER_W, BANNER_H = 1000, 260


def ginkgo_leaf(r: float) -> tuple[str, list[str]]:
    """Outline path and vein paths of a ginkgo leaf.

    The leaf's base (where the stem joins) is at 0,0 and the blade fans
    upward to radius r, with a notch in the middle of the outer edge.
    """
    lo, hi = 26.0, 154.0  # Fan spread, in degrees from the +x axis.

    def radius(deg: float) -> float:
        k = 1 + 0.02 * math.sin(math.radians(deg) * 23)  # Wavy outer edge.
        d = abs(deg - 90)
        if d < 9:
            k *= 1 - 0.28 * (1 - d / 9)  # The notch that splits the leaf in two.
        for end in (lo, hi):  # Round off the two outer corners.
            e = abs(deg - end)
            if e < 16:
                k *= 1 - 0.12 * (1 - e / 16) ** 2
        return r * k

    def point(deg: float, rr: float) -> tuple[float, float]:
        return rr * math.cos(math.radians(deg)), -rr * math.sin(math.radians(deg))

    steps = 96
    edge = [point(deg, radius(deg)) for deg in
            (hi - (hi - lo) * i / steps for i in range(steps + 1))]
    (lx, ly), (rx, ry) = edge[0], edge[-1]
    d = [f"M0 0 Q{fmt(lx * 0.35)} {fmt(ly * 0.62)} {fmt(lx)} {fmt(ly)}"]
    d += [f"L{fmt(x)} {fmt(y)}" for x, y in edge[1:]]
    d.append(f"Q{fmt(rx * 0.35)} {fmt(ry * 0.62)} 0 0Z")

    veins = []
    for i in range(1, 30):
        deg = hi - (hi - lo) * i / 30
        x0, y0 = point(deg, r * 0.05)
        x1, y1 = point(deg, radius(deg) * 0.96)
        # Each vein bends slightly, like the forked veins of a real leaf.
        mx, my = point(deg + (90 - deg) * 0.06, radius(deg) * 0.5)
        veins.append(f"M{fmt(x0)} {fmt(y0)}Q{fmt(mx)} {fmt(my)} {fmt(x1)} {fmt(y1)}")
    return " ".join(d), veins


def _leaf(theme: dict[str, str], ident: str, r: float, stem: float) -> list[str]:
    outline, veins = ginkgo_leaf(r)
    sw = max(r * 0.035, 1.2)
    return [
        f'<path d="M0 0C{fmt(r * 0.02)} {fmt(stem * 0.4)} {fmt(r * 0.1)} {fmt(stem * 0.75)} '
        f'{fmt(r * 0.06)} {fmt(stem)}" fill="none" stroke="{theme["stem"]}" '
        f'stroke-width="{fmt(sw)}" stroke-linecap="round"/>',
        f'<clipPath id="clip-{ident}"><path d="{outline}"/></clipPath>',
        f'<path d="{outline}" fill="url(#leaf)"/>',
        f'<g clip-path="url(#clip-{ident})" fill="none" stroke="{theme["vein"]}" '
        f'stroke-width="{fmt(max(r / 110, 0.5))}" stroke-opacity="0.35">'
        + "".join(f'<path d="{v}"/>' for v in veins) + "</g>",
    ]


def _grain(theme: dict[str, str]) -> list[str]:
    """A few wavy lines on the right, like wood grain, fading in from the left."""
    lines = []
    for k in range(8):
        y0 = 18 + k * 32
        pts = []
        for i in range(0, 61):
            x = 520 + i * 8
            y = (y0 + 7 * math.sin(x / 74 + k * 0.9) + 3 * math.sin(x / 23 + k * 1.7)
                 + 10 * math.sin(k * 0.6) * (x - 520) / 480)
            pts.append(f"{fmt(x)} {fmt(y)}")
        lines.append(f'<path d="M{" L".join(pts)}"/>')
    return [
        '<linearGradient id="fade" x1="520" x2="780" y1="0" y2="0" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient>',
        f'<mask id="grain-mask"><rect x="0" y="0" width="{BANNER_W}" height="{BANNER_H}" '
        'fill="url(#fade)"/></mask>',
        f'<g mask="url(#grain-mask)" fill="none" stroke="{theme["grain"]}" '
        'stroke-opacity="0.09" stroke-width="1.2">' + "".join(lines) + "</g>",
    ]


def render_banner_svg(cfg: Config, theme: str) -> str:
    t = THEMES[theme]
    p: list[str] = []
    add = p.append
    tagline = " ".join(cfg.tagline)
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{BANNER_W}" height="{BANNER_H}" '
        f'viewBox="0 0 {BANNER_W} {BANNER_H}" role="img" aria-labelledby="title">')
    add(f'<title id="title">{esc(cfg.name)}: {esc(tagline)}</title>')
    add("<style>"
        f".s{{font-family:{SANS}}}.m{{font-family:{MONO}}}"
        ".sway{animation:sway 7s ease-in-out infinite}"
        ".drift{animation:drift 11s ease-in-out infinite}"
        ".drift2{animation:drift 13s ease-in-out -4s infinite reverse}"
        "@keyframes sway{0%,100%{transform:rotate(-2.5deg)}50%{transform:rotate(2.5deg)}}"
        "@keyframes drift{0%,100%{transform:translate(0,0) rotate(0)}"
        "50%{transform:translate(5px,9px) rotate(12deg)}}"
        "@media (prefers-reduced-motion:reduce){.sway,.drift,.drift2{animation:none}}"
        "</style>")
    add("<defs>")
    add(f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{t["bg"]}"/><stop offset="1" stop-color="{t["bg2"]}"/>'
        "</linearGradient>")
    add(f'<linearGradient id="leaf" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{t["leaf_hi"]}"/><stop offset="1" stop-color="{t["leaf_lo"]}"/>'
        "</linearGradient>")
    add("</defs>")
    add(f'<rect x="0.5" y="0.5" width="{BANNER_W - 1}" height="{BANNER_H - 1}" rx="14" '
        f'fill="url(#bg)" stroke="{t["border"]}"/>')
    add(f'<clipPath id="card"><rect x="0.5" y="0.5" width="{BANNER_W - 1}" '
        f'height="{BANNER_H - 1}" rx="14"/></clipPath>')
    add('<g clip-path="url(#card)">')
    p.extend(_grain(t))

    # Leaves: one large on a stem, two small ones drifting. Each outer group places
    # the leaf; the inner group animates around the leaf's base at 0,0.
    add('<g transform="translate(852 214) rotate(-10)"><g class="sway">')
    p.extend(_leaf(t, "big", 112, 70))
    add("</g></g>")
    add('<g transform="translate(722 88) rotate(38)"><g class="drift">')
    p.extend(_leaf(t, "small", 30, 18))
    add("</g></g>")
    add('<g transform="translate(958 74) rotate(-48)"><g class="drift2">')
    p.extend(_leaf(t, "tiny", 20, 12))
    add("</g></g>")
    add("</g>")

    # Text
    x = 56
    if cfg.eyebrow:
        add(f'<text class="m" x="{x}" y="66" font-size="15" fill="{t["accent"]}">'
            f"{esc(cfg.eyebrow)}</text>")
    add(f'<text class="s" x="{x}" y="122" font-size="54" font-weight="700" '
        f'letter-spacing="-0.5" fill="{t["text"]}">{esc(cfg.name)}</text>')
    for i, line in enumerate(cfg.tagline):
        add(f'<text class="s" x="{x}" y="{160 + i * 27}" font-size="20" '
            f'fill="{t["muted"]}">{esc(line)}</text>')
    cy = 160 + 27 * (max(len(cfg.tagline), 1) - 1) + 19  # Chips sit under the last line.
    cx = float(x)
    for chip in cfg.chips:
        w = len(chip) * 7.7 + 24  # Monospace: every character is about 0.6em wide.
        add(f'<rect x="{fmt(cx)}" y="{cy}" width="{fmt(w)}" height="26" rx="13" '
            f'fill="{t["chip_bg"]}" stroke="{t["chip_border"]}"/>')
        add(f'<text class="m" x="{fmt(cx + w / 2)}" y="{cy + 17.5}" font-size="12.5" '
            f'text-anchor="middle" fill="{t["chip_text"]}">{esc(chip)}</text>')
        cx += w + 10
    add("</svg>")
    return "\n".join(p) + "\n"


# --------------------------------------------------------------------------- #
# Running it
# --------------------------------------------------------------------------- #

def write_if_changed(path: Path, content: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def banners(cfg: Config, assets: Path) -> dict[Path, str]:
    return {assets / f"header-{theme}.svg": render_banner_svg(cfg, theme) for theme in THEMES}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def summary(lines: list[str]) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def run(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    readme_path: Path = args.readme
    readme = readme_path.read_text(encoding="utf-8")
    failures = 0
    report = ["### Profile refresh", ""]

    # Fail early on a README without markers, before spending any API calls.
    replace_section(readme, "featured", "")

    if args.check:
        stale = [rel(path) for path, svg in banners(cfg, args.assets).items()
                 if not path.exists() or path.read_text(encoding="utf-8") != svg]
        if stale:
            error("Out of date: " + ", ".join(stale)
                  + ". Run `python3 scripts/refresh.py --offline` and commit the result.")
            return 1
        log("Banner and README markers are up to date.")
        return 0

    for path, svg in banners(cfg, args.assets).items():
        if write_if_changed(path, svg):
            report.append(f"- Redrew `{rel(path)}`")
    if args.offline:
        log("Offline: drew the banner only.")
        return 0

    if args.fixture:
        data = json.loads(args.fixture.read_text(encoding="utf-8"))
        get_user = lambda: data["user"]  # noqa: E731
        get_featured = lambda: data["featured"]  # noqa: E731
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            error("Set GITHUB_TOKEN (for example: GITHUB_TOKEN=$(gh auth token)).")
            return 2
        now = dt.datetime.now(dt.timezone.utc)
        get_user = lambda: fetch_user(cfg, token, now)  # noqa: E731
        get_featured = lambda: fetch_featured(cfg, token)  # noqa: E731

    try:
        activity = summarize_activity(get_user(), cfg)
        for theme in THEMES:
            write_if_changed(args.out / f"stats-{theme}.svg", render_stats_svg(activity, theme))
        report.append(f"- Stats card: {activity.total:,} contributions, "
                      f"{activity.current_streak}-day streak")
    except (GitHubError, KeyError, TypeError, ValueError) as e:
        failures += 1
        error(f"Stats card not updated: {e}")
        report.append(f"- ⚠️ Stats card not updated: {e}")

    if cfg.featured_repo:
        try:
            featured = summarize_featured(get_featured(), cfg)
            body = render_featured_md(featured, cfg.tz)
            if write_if_changed(readme_path, replace_section(readme, "featured", body)):
                report.append(f"- README: updated the {featured.title} section")
            else:
                report.append("- README: no changes")
        except (GitHubError, KeyError, TypeError, ValueError) as e:
            failures += 1
            error(f"Featured section not updated: {e}")
            report.append(f"- ⚠️ Featured section not updated: {e}")

    summary(report)
    for line in report[2:]:
        log(line)
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=ROOT / "profile.toml")
    ap.add_argument("--readme", type=Path, default=ROOT / "README.md")
    ap.add_argument("--assets", type=Path, default=ROOT / "assets",
                    help="where the banner goes (default: assets/)")
    ap.add_argument("--out", type=Path, default=ROOT / "build",
                    help="where the stats cards go (default: build/)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="draw the banner only; no network")
    mode.add_argument("--check", action="store_true",
                      help="exit 1 if the committed banner is out of date (no network)")
    mode.add_argument("--fixture", type=Path, help="use saved API data instead of the network")
    args = ap.parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
        error(str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
