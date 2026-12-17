"""Collect only aggregate counts for the public repositories in the gallery."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
import json
import os
import re
from urllib.error import HTTPError
from urllib.request import urlopen

from metrics import NOW, ROOT, github_path, request

STAMP = NOW.strftime("%Y-%m-%dT%H:%MZ")
PUBLIC_REPORT = "https://fantuz.github.io/traffic.json"


def repositories(projects):
    return [key for slug, data in projects.items()
            for key in data.get("components", {slug: data})]


def aggregate(count, unique, last):
    if type(count) is not int or type(unique) is not int or not 0 <= unique <= count:
        raise ValueError("Invalid traffic count")
    return {"count": count, "unique": unique,
            "last": date.fromisoformat(last).isoformat() if last is not None else None}


def totals(payload, channel):
    # Daily unique counts double-count returning visitors and cloners.
    days = [date.fromisoformat(row["timestamp"][:10]) for row in payload[channel]]
    return aggregate(payload["count"], payload["uniques"], max(days).isoformat() if days else None)


def public_reports(projects, *snapshots):
    """Keep only the newest valid counts and dates for each gallery repository."""
    result = {}
    for repo in repositories(projects):
        best = None
        for snapshot in snapshots:
            item = snapshot.get(repo) if isinstance(snapshot, dict) else None
            if not item:
                continue
            try:
                stamp = datetime.strptime(item["captured"], "%Y-%m-%dT%H:%MZ").strftime("%Y-%m-%dT%H:%MZ")
                if stamp > STAMP or (best and stamp <= best["captured"]):
                    continue
                clean = {"captured": stamp}
                for channel in ("views", "clones"):
                    data = item[channel]
                    clean[channel] = aggregate(data["count"], data["unique"], data["last"])
                best = clean
            except (KeyError, ValueError, TypeError):
                continue
        result[repo] = best
    return result


def last_deployment():
    # This public file contains exactly the aggregate data in the traffic table.
    # Never send the repository credentials to the Pages host.
    try:
        with urlopen(PUBLIC_REPORT, timeout=10) as response:
            return json.loads(response.read(256 * 1024))
    except (OSError, ValueError):
        print("::warning::Previous Pages report unavailable. Using the checked-in backup if needed.")
        return {}


def read(repo, token):
    if not re.fullmatch(r"[\w.-]+", repo) or repo in (".", ".."):
        raise ValueError("Invalid repository")
    info, _ = request(repo, token=token)
    if info["private"] or info["full_name"].lower() != github_path(repo).lower():
        raise ValueError("Expected a public gallery repository")
    report = {"captured": STAMP}
    for channel in ("views", "clones"):
        payload, _ = request(f"{repo}/traffic/{channel}", token=token, per="day")
        report[channel] = totals(payload, channel)
    return report


def collect(projects, previous, tokens):
    def one(repo):
        owner = github_path(repo).split("/")[0]
        if tokens.get(owner):
            try:
                return repo, read(repo, tokens[owner]), True
            except (OSError, KeyError, ValueError, TypeError) as exc:
                reason = f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
                print(f"::warning::Traffic unavailable for {owner}/{repo} ({reason}). Using dated backup if available.")
        return repo, previous.get(repo), False
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(one, repositories(projects)))
    for owner in sorted({github_path(repo).split("/")[0] for repo, _, _ in rows}):
        group = [ok for repo, _, ok in rows if github_path(repo).startswith(owner + "/")]
        if not tokens.get(owner):
            print(f"::warning::{owner.upper()}_TRAFFIC_TOKEN missing. Showing saved reports for {owner}.")
        print(f"{owner}: refreshed {sum(group)}/{len(group)} traffic reports.")
    return {repo: report for repo, report, _ in rows}


if __name__ == "__main__":
    path = ROOT / "_traffic.json"
    previous = json.loads(path.read_text("utf-8")) if path.exists() else {}
    projects = json.loads((ROOT / "_metrics.json").read_text("utf-8"))["projects"]
    # GH_TOKEN is only used for a local refresh. The Actions token is scoped
    # to the portfolio and is supplied to the separate public metrics step.
    local = None if os.getenv("GITHUB_ACTIONS") else os.getenv("GH_TOKEN")
    tokens = {owner: os.getenv(owner.upper() + "_TRAFFIC_TOKEN") or local
              for owner in ("fantuz", "fantuznet")}
    result = collect(projects, public_reports(projects, previous), tokens)
    if os.getenv("GITHUB_ACTIONS") and any(not r or r["captured"] != STAMP for r in result.values()):
        result = public_reports(projects, result, last_deployment())
    path.write_text(json.dumps(result, indent=2) + "\n", "utf-8", newline="\n")
