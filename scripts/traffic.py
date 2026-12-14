"""Collect only aggregate counts for the public repositories in the gallery."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
import os
import re
from urllib.error import URLError

from metrics import NOW, ROOT, github_path, request


def repositories(projects):
    return [key for slug, data in projects.items()
            for key in data.get("components", {slug: data})]


def totals(payload, channel):
    # Daily unique counts double-count returning visitors and cloners.
    count, unique = payload["count"], payload["uniques"]
    if type(count) is not int or type(unique) is not int or not 0 <= unique <= count:
        raise ValueError("Invalid traffic count")
    days = [date.fromisoformat(row["timestamp"][:10]) for row in payload[channel]]
    return {"count": count, "unique": unique,
            "last": max(days).isoformat() if days else None}


def read(repo, token):
    if not re.fullmatch(r"[\w.-]+", repo) or repo in (".", ".."):
        raise ValueError("Invalid repository")
    info, _ = request(repo, token=token)
    if info["private"] or info["full_name"].lower() != github_path(repo).lower():
        raise ValueError("Expected a public gallery repository")
    report = {"captured": NOW.strftime("%Y-%m-%dT%H:%MZ")}
    for channel in ("views", "clones"):
        payload, _ = request(f"{repo}/traffic/{channel}", token=token, per="day")
        report[channel] = totals(payload, channel)
    return report


def collect(projects, previous, tokens):
    def one(repo):
        owner = github_path(repo).split("/")[0]
        if tokens.get(owner):
            try:
                return repo, read(repo, tokens[owner])
            except (URLError, TimeoutError, ConnectionError, KeyError, ValueError, TypeError):
                print(f"::warning::Traffic unavailable for {owner}/{repo}. Keeping dated fallback if available.")
        return repo, previous.get(repo)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(one, repositories(projects)))


if __name__ == "__main__":
    path = ROOT / "_traffic.json"
    previous = json.loads(path.read_text("utf-8")) if path.exists() else {}
    projects = json.loads((ROOT / "_metrics.json").read_text("utf-8"))["projects"]
    # GH_TOKEN is only used for a local refresh. The Actions token is scoped
    # to the portfolio and is supplied to the separate public metrics step.
    local = None if os.getenv("GITHUB_ACTIONS") else os.getenv("GH_TOKEN")
    tokens = {owner: os.getenv(owner.upper() + "_TRAFFIC_TOKEN") or local
              for owner in ("fantuz", "fantuznet")}
    if any(tokens.values()):
        result = collect(projects, previous, tokens)
        path.write_text(json.dumps(result, indent=2) + "\n", "utf-8", newline="\n")
        print("Traffic reports available:", sum(bool(item) for item in result.values()))
    else:
        print("Using checked-in traffic reports with their original dates.")
