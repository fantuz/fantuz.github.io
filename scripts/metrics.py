"""Measure only the public repositories linked by Browser Studio's project cards."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime.now(timezone.utc).replace(microsecond=0)
START = (NOW - timedelta(days=364)).replace(hour=0, minute=0, second=0)
HSYNC = ("hsync-desktop", "hsync-client", "hsync-server", "hsync-common")
CLOC = "https://github.com/AlDanial/cloc/releases/download/v2.12/cloc-2.12.pl"
DIGEST = "621592d34f835ef178115a1643f15ebc8e73ec1d47b5484c46376fc15b78f03e"
CARD = re.compile(r'<article\b[^>]*>\s*<a href="(?:\./|https://fantuznet\.github\.io/|https://github\.com/fantuz/)([\w.-]+)/?">')
# Gallery keys are unique across owners. A project's website can be hosted
# separately from its source, as with the SDR Revival guide.
FANTUZNET = {"OpenTheremin_V4_with_MIDI", "SDR-revival"}


def github_path(path):
    repo = path.partition("/")[0]
    owner = "fantuznet" if repo in FANTUZNET else "fantuz"
    return f"{owner}/{path}"


def github_url(repo):
    return "https://github.com/" + github_path(repo)


# Exclude packaged copies even when their HTML is different from the original JS.
EXCLUDE = {
    "KORG-VOLCA-revival": {"studio.html", "docs/index.html", "recovery/index.html"},
    "onetagger": {"crates/onetagger-platforms/src/bandcamp_genres.rs"},
}
IGNORED = {".git", "vendor", "third_party", "third-party", "node_modules", "deps",
           "dist", "target", "__pycache__", "fixtures", "testdata", "wordlist-data"}
SOURCE = set("""
    asm bash bat c cc cjs cmd cpp cs css cxx dart el ex exs fish fs go h hpp hs html htm
    java js jsx kt kts less lua m make mjs mm php pl pm proto ps1 py pyw rb rs s sass
    scala scss sh sql swift ts tsx vue zsh cmake cu cuh zig ino iss
""".split())


def fetch(url, *, api=False, token=None):
    headers = {"User-Agent": "fantuz-browser-studio"}
    # Credentials only go to GitHub's REST API. Source archives are public.
    if api and (token or os.getenv("GH_TOKEN")):
        headers["Authorization"] = "Bearer " + (token or os.environ["GH_TOKEN"])
    for attempt in range(3):
        try:
            return urlopen(Request(url, headers=headers), timeout=60)
        except (URLError, TimeoutError) as exc:
            if attempt == 2 or isinstance(exc, HTTPError) and exc.code < 500:
                raise
            time.sleep(2 ** attempt)


def request(path, *, token=None, **params):
    url = "https://api.github.com/repos/" + github_path(path) + "?" + urlencode(params)
    with fetch(url, api=True, token=token) as response:
        return json.load(response), response.headers.get("Link", "")


def pages(path, key=None, **params):
    page = 1
    while True:
        result, links = request(path, page=page, per_page=100, **params)
        yield from (result[key] if key else result)
        if 'rel="next"' not in links:
            return
        page += 1


def history(repo):
    # One result per page makes the last page number the reachable commit count.
    result, links = request(repo + "/commits", per_page=1)
    last = re.search(r'[?&]page=(\d+)[^>]*>;\s*rel="last"', links)
    if not result or ('rel="next"' in links and not last):
        raise ValueError("Cannot count the history of " + repo)
    tip = result[0]
    return tip["sha"], int(last[1]) if last else 1, tip["commit"]["committer"]["date"]


def source_file(repo, name):
    path = PurePosixPath(name)
    if repo == "rfm12b-calculator" and name.startswith(("branches/", "RFM12B Command Calculator - JeeLabs")):
        return False
    if (name in EXCLUDE.get(repo, set()) or IGNORED.intersection(path.parts)
            or ".min." in path.name or ".bundle." in path.name
            or name.startswith("cmd/entropy-server/internal/wordlist/data/")):
        return False
    return (path.suffix.lower()[1:] in SOURCE or path.name in {"Makefile", "Dockerfile",
            "CMakeLists.txt", "GNUmakefile", "03_nslu2_factory_mac"})


def cloc_script(directory):
    script = directory / "cloc.pl"
    if os.getenv("CLOC_PL"):
        data = Path(os.environ["CLOC_PL"]).read_bytes()
    else:
        with fetch(CLOC) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected cloc digest")
    script.write_bytes(data)
    return script


def count_lines(repo, sha, tool):
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("Invalid revision")
    with tempfile.TemporaryDirectory(dir=tool.parent) as temp:
        directory = Path(temp)
        url = f"https://codeload.github.com/{github_path(repo)}/tar.gz/{sha}"
        count = 0
        # Never check out or run project code. Only copy regular source files,
        # with local names that preserve the language extension for cloc.
        with fetch(url) as response, tarfile.open(fileobj=response, mode="r|gz") as archive:
            for member in archive:
                name = member.name.partition("/")[2]
                if not member.isfile() or not source_file(repo, name):
                    continue
                path = PurePosixPath(name)
                count += 1
                if not path.suffix or path.name == "CMakeLists.txt":
                    output = directory / str(count) / path.name
                    output.parent.mkdir()
                else:
                    output = directory / (str(count) + path.suffix)
                with archive.extractfile(member) as stream, output.open("wb") as f:
                    shutil.copyfileobj(stream, f)
        if not count:
            return {}
        # Keep paths relative for Git for Windows' bundled Perl.
        env = os.environ.copy()
        env.pop("GH_TOKEN", None)
        result = subprocess.check_output(
            [os.environ.get("PERL", "perl"), "../cloc.pl", "--quiet", "--json",
             "--skip-uniqueness", "."],
            cwd=directory, env=env, timeout=120)
        report = json.loads(result)
        if not report.get("SUM"):
            raise ValueError("No cloc results for " + repo)
        return {key: value["code"] for key, value in sorted(report.items())
                if key not in {"header", "SUM"} and value["code"]}


def release_counts(repo, records=None):
    releases = downloads = 0
    for release in pages(repo + "/releases"):
        if release["draft"]:
            continue
        releases += 1
        assets = release["assets"]
        if len(assets) >= 30:
            assets = list(pages(f"{repo}/releases/{release['id']}/assets"))
        downloads += sum(a["download_count"] for a in assets)
        if records is not None and release.get("published_at"):
            records.append(dict(repo=repo, tag=release["tag_name"], date=release["published_at"],
                                preview=release["prerelease"], assets=[a["name"] for a in assets]))
    return releases, downloads


def activity(repo, sha):
    # Pin the history to the same revision used by the line counter. Only
    # daily counts leave this step. UTC days include the current partial day.
    days = Counter()
    for commit in pages(repo + "/commits", sha=sha, since=START.isoformat(), until=NOW.isoformat()):
        date = commit["commit"]["committer"]["date"][:10]
        if START.date().isoformat() <= date <= NOW.date().isoformat():
            days[date] += 1
    return dict(sorted(days.items()))


# Only completed steps that explicitly name tests. A matrix executes the
# same step once per platform. Do not count setup, artifacts or skipped jobs.
TEST = re.compile(r"\b(?:tests?|testing|pytest|unittest|ctest|jest|vitest|nextest)\b", re.I)
AUXILIARY = re.compile(r"^(?:post |set up |setup |upload |download |install |checkout |cache |prepare |publish |collect )", re.I)


def test_step(step):
    return bool(step["conclusion"] in ("success", "failure") and TEST.search(step["name"])
                and not AUXILIARY.search(step["name"]))


def ci(repo, branch, sha):
    runs, _ = request(repo + "/actions/runs", branch=branch, per_page=100)
    candidates = [r for r in runs["workflow_runs"]
                  if r["event"] in {"push", "workflow_dispatch"}
                  and r["path"].startswith(".github/workflows/")
                  and r["conclusion"] != "skipped"]
    if not candidates:
        return {"state": "none", "jobs": 0, "steps": 0}
    # A documentation-only push may have no build. Identify the exact revision
    # tested and flag a previous build instead of attributing it to the tip.
    revision = next((r["head_sha"] for r in candidates if r["head_sha"] == sha),
                    candidates[0]["head_sha"])
    builds = {}
    for run in candidates:
        if run["head_sha"] == revision:
            builds.setdefault(run["workflow_id"], run)
    states = {run["conclusion"] for run in builds.values()}
    if states.intersection({"failure", "timed_out", "startup_failure", "action_required"}):
        state = "failed"
    elif None in states:
        state = "running"
    elif states == {"success"}:
        state = "passed"
    else:
        state = "incomplete"
    jobs = steps = 0
    run_ids, successful_jobs = [], []
    evidence = next(iter(builds.values()))["id"]
    for run in builds.values():
        run_ids.append(run["id"])
        if ((state == "failed" and run["conclusion"] in {"failure", "timed_out", "startup_failure", "action_required"})
                or (state == "running" and run["conclusion"] is None)):
            evidence = run["id"]
        for job in pages(f"{repo}/actions/runs/{run['id']}/jobs", "jobs"):
            jobs += int(job["conclusion"] in ("success", "failure"))
            if job["conclusion"] == "success":
                successful_jobs.append(job["id"])
            steps += sum(map(test_step, job.get("steps") or []))
    return {"state": state, "revision": revision, "runs": run_ids, "jobs": jobs, "steps": steps,
            "evidence": evidence, "successful_jobs": sorted(successful_jobs)}


def measure(repo, tool, previous):
    info, _ = request(repo)
    if info["private"] or info["full_name"].lower() != github_path(repo).lower():
        raise ValueError("Expected public portfolio repository")
    sha, commits, committed = history(repo)
    languages = (previous["languages"] if previous.get("sha") == sha and "languages" in previous
                 else count_lines(repo, sha, tool))
    lines = sum(languages.values())
    days = activity(repo, sha)
    records = []
    releases, downloads = release_counts(repo, records)
    records.sort(key=lambda entry: entry["date"], reverse=True)
    stable = next((entry for entry in records if not entry["preview"]), {})
    recent = [r for r in records if r["date"][:10] >= (NOW - timedelta(days=29)).date().isoformat()]
    checks = ci(repo, info["default_branch"], sha)
    print(repo, sha[:8], commits, lines, releases, downloads, checks["state"], flush=True)
    return dict(sha=sha, committed=committed, commits=commits, lines=lines, releases=releases,
                downloads=downloads, ci=checks, languages=languages, activity=days,
                latest=records[:5], stable=stable.get("tag"), stable_assets=stable.get("assets", []),
                recent=len(recent), fork=info["fork"],
                stars=info["stargazers_count"], forks=info["forks_count"])


def group_hsync(parts):
    # The umbrella repository contains documentation. Keep the individual
    # measurements so every result is traceable and cached by its own SHA.
    group = {key: sum(item[key] for item in parts.values())
             for key in ("commits", "lines", "releases", "downloads", "recent", "stars", "forks")}
    for key in ("languages", "activity"):
        counts = Counter()
        for item in parts.values():
            counts.update(item[key])
        group[key] = dict(sorted(counts.items()))
    group["latest"] = sorted((r for item in parts.values() for r in item["latest"]),
                             key=lambda item: item["date"], reverse=True)[:5]
    group["stable"] = None
    group["components"] = parts
    return group


def collect(html, previous):
    names = CARD.findall(html)
    if not names or len(names) != len(set(names)):
        raise ValueError("Expected unique project links")
    targets = names.copy()
    cached = previous.copy()
    if "hsync" in names:
        targets.extend(HSYNC)
        cached.update(previous.get("hsync", {}).get("components", {}))
    with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(max_workers=3) as pool:
        tool = cloc_script(Path(temp))
        tasks = {repo: pool.submit(measure, repo, tool, cached.get(repo, {})) for repo in targets}
        data = {repo: task.result() for repo, task in tasks.items()}
    if "hsync" in names:
        data["hsync"] = group_hsync({repo: data[repo] for repo in ("hsync", *HSYNC)})
    return {name: data[name] for name in names}


if __name__ == "__main__":
    snapshot = ROOT / "_metrics.json"
    old = json.loads(snapshot.read_text("utf-8")) if snapshot.exists() else {}
    projects = collect((ROOT / "index.html").read_text("utf-8"), old.get("projects", {}))
    data = dict(updated=NOW.strftime("%Y-%m-%dT%H:%MZ"), projects=projects)
    snapshot.write_text(json.dumps(data, indent=2) + "\n", "utf-8", newline="\n")
