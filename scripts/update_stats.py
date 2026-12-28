#!/usr/bin/env python3
"""Fetches live GitHub metrics via GraphQL API and renders theme-aware Bento SVGs."""

import datetime
import html
import json
import os
import sys
import urllib.request

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace"

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "divider": "#21262d",
        "title": "#f0f6fc",
        "text": "#9198a1",
        "muted": "#6e7681",
        "eyebrow": "#8b949e",
        "accent": "#58a6ff",
        "greenDot": "#3fb950",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "divider": "#eaeef2",
        "title": "#1f2328",
        "text": "#59636e",
        "muted": "#818b98",
        "eyebrow": "#59636e",
        "accent": "#0969da",
        "greenDot": "#1a7f37",
    },
}


def fmt_num(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def graphql(query: str, token: str, variables: dict | None = None) -> dict:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "whoisnathaliamelo-profile-stats",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "errors" in body:
        raise RuntimeError(f"GraphQL error: {body['errors']}")
    return body["data"]


def fetch_metrics(username: str, token: str) -> dict:
    base_query = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        repositories(privacy: PUBLIC, ownerAffiliations: OWNER) {
          totalCount
        }
        lastYear: contributionsCollection {
          contributionCalendar {
            totalContributions
          }
        }
      }
    }
    """
    data = graphql(base_query, token, {"login": username})["user"]
    start_year = int(data["createdAt"][:4])
    current_year = datetime.datetime.now(datetime.timezone.utc).year

    year_blocks = []
    for y in range(start_year, current_year + 1):
        year_blocks.append(
            f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") {{\n'
            f"  totalCommitContributions\n"
            f"  restrictedContributionsCount\n"
            f"  contributionCalendar {{ totalContributions }}\n"
            f"}}"
        )

    years_query = f"""
    query($login: String!) {{
      user(login: $login) {{
        {chr(10).join(year_blocks)}
      }}
    }}
    """
    ydata = graphql(years_query, token, {"login": username})["user"]

    total_commits = 0
    total_contribs = 0
    for y in range(start_year, current_year + 1):
        yd = ydata[f"y{y}"]
        total_commits += yd["totalCommitContributions"] + yd["restrictedContributionsCount"]
        total_contribs += yd["contributionCalendar"]["totalContributions"]

    return {
        "total_commits": total_commits,
        "total_contribs": total_contribs,
        "last_year_contribs": data["lastYear"]["contributionCalendar"]["totalContributions"],
        "public_repos": data["repositories"]["totalCount"],
        "start_year": start_year,
    }


def render_svgs(metrics: dict, assets_dir: str) -> None:
    os.makedirs(assets_dir, exist_ok=True)
    W, H = 840, 112
    COL1, COL2 = 280, 560

    commits_str = fmt_num(metrics["total_commits"])
    contribs_str = fmt_num(metrics["total_contribs"])
    last_yr_str = fmt_num(metrics["last_year_contribs"])
    repos_str = fmt_num(metrics["public_repos"])

    for tn, t in THEMES.items():
        # Section header 03
        sec = [
            '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="36" viewBox="0 0 840 36">',
            f'<text x="2" y="27" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{t["accent"]}">03</text>',
            f'<text x="28" y="27" font-family="{MONO}" font-size="11.5" font-weight="600" letter-spacing="1.4" fill="{t["eyebrow"]}">ATIVIDADE NO GITHUB</text>',
            f'<line x1="204" y1="23" x2="646" y2="23" stroke="{t["divider"]}" stroke-width="1"/>',
            f'<circle cx="660" cy="23" r="3" fill="{t["greenDot"]}"/>',
            f'<text x="838" y="26.5" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{t["muted"]}">atualizado automaticamente</text>',
            "</svg>",
        ]
        with open(os.path.join(assets_dir, f"sec-stats-{tn}.svg"), "w", encoding="utf-8") as f:
            f.write("".join(sec))

        # 3-column metrics Bento card
        card = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
            f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}"/>',
            f'<line x1="{COL1}" y1="20" x2="{COL1}" y2="{H-20}" stroke="{t["divider"]}" stroke-width="1"/>',
            f'<line x1="{COL2}" y1="20" x2="{COL2}" y2="{H-20}" stroke="{t["divider"]}" stroke-width="1"/>',
            # Column 1: Commits
            f'<text x="28" y="32" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.1" fill="{t["eyebrow"]}">COMMITS REALIZADOS</text>',
            f'<text x="28" y="68" font-family="{SANS}" font-size="28" font-weight="600" fill="{t["title"]}">{html.escape(commits_str)}</text>',
            f'<text x="28" y="90" font-family="{MONO}" font-size="11" fill="{t["muted"]}">repositórios públicos e privados</text>',
            # Column 2: Total Contributions
            f'<text x="{COL1+28}" y="32" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.1" fill="{t["eyebrow"]}">CONTRIBUIÇÕES TOTAIS</text>',
            f'<text x="{COL1+28}" y="68" font-family="{SANS}" font-size="28" font-weight="600" fill="{t["title"]}">{html.escape(contribs_str)}</text>',
            f'<text x="{COL1+28}" y="90" font-family="{MONO}" font-size="11" fill="{t["muted"]}">{html.escape(last_yr_str)} nos últimos 12 meses</text>',
            # Column 3: Public Repositories
            f'<text x="{COL2+28}" y="32" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="1.1" fill="{t["eyebrow"]}">PROJETOS PÚBLICOS</text>',
            f'<text x="{COL2+28}" y="68" font-family="{SANS}" font-size="28" font-weight="600" fill="{t["title"]}">{html.escape(repos_str)}</text>',
            f'<text x="{COL2+28}" y="90" font-family="{MONO}" font-size="11" fill="{t["muted"]}">fullstack, front-end e mobile</text>',
            "</svg>",
        ]
        with open(os.path.join(assets_dir, f"stats-{tn}.svg"), "w", encoding="utf-8") as f:
            f.write("".join(card))


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    username = os.environ.get("GITHUB_USER", "whoisnathaliamelo").strip()
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assets_dir = os.path.join(repo_root, "assets")

    if not token:
        print("Error: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
        return 1

    metrics = fetch_metrics(username, token)
    print(f"Fetched metrics for {username}: {metrics}")
    render_svgs(metrics, assets_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
