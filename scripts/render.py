"""Render the latest complete measurements directly into the static homepage."""
from datetime import datetime
from html import escape
import json
import re
import shutil

from metrics import CARD, ROOT, github_url
from insights import resources, sections
from traffic import repositories

ICONS = {
    "star": '<path d="M12 3l2.8 5.8 6.4.9-4.6 4.5 1.1 6.4L12 17.5l-5.7 3.1 1.1-6.4-4.6-4.5 6.4-.9Z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
    "clones": '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M6 15H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v1"/>',
    "cloners": '<circle cx="6" cy="5" r="2.4"/><circle cx="18" cy="5" r="2.4"/><circle cx="12" cy="19" r="2.4"/><path d="M6 8v1q0 3 3 3h6q3 0 3-3V8m-6 4v4"/>',
    "views": '<path d="M2 12Q12-3 22 12Q12 27 2 12Z"/><circle cx="12" cy="12" r="3"/>',
    "visitors": '<circle cx="9" cy="7" r="4"/><path d="M2 21v-2a7 6 0 0 1 14 0v2m0-18a4 4 0 0 1 0 8m2 3q4 1 4 6"/>',
    "commits": '<circle cx="12" cy="12" r="5"/><path d="M2 12h5m10 0h5"/>',
    "lines": '<path d="m7 6-6 6 6 6m10-12 6 6-6 6M14 3l-4 18"/>',
    "releases": '<path d="M3 3h9l9 9-9 9-9-9Z"/><circle cx="8" cy="8" r="1"/>',
    "downloads": '<path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/>',
    "expand": '<path d="m6 9 6 6 6-6"/>',
    "test": '<path d="M7 3h10m-7 0v6l-6 10q-1 2 2 2h12q3 0 2-2L14 9V3M8 14h8"/>',
}
LABELS = {"commits": "Commits", "lines": "Lines of code", "releases": "Releases",
          "downloads": "Release downloads"}
STATES = {"none": "No build", "passed": "CI passed", "failed": "CI failed",
          "running": "CI running", "incomplete": "CI stopped"}


def icon(key):
    return ('<svg aria-hidden="true" width="26" height="26" viewBox="0 0 24 24" '
            'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round">{ICONS[key]}</svg>')


def label(count, noun):
    return f"{count:,} {noun}" + ("" if count == 1 else "s")


def tip(repo, data):
    parts = data.get("components", {repo: data})
    slug, record = max(parts.items(), key=lambda part: part[1]["committed"])
    return record["committed"], slug, record["sha"]


def commit_link(latest, *, show_repo=False):
    stamp, slug, sha = latest
    label = datetime.fromisoformat(stamp).strftime("%d %b %Y · %H:%M UTC")
    prefix = escape(slug) + " · " if show_repo else ""
    return (f'<a href="{github_url(slug)}/commit/{sha}" title="{escape(slug)} · {sha[:8]}">'
            f'{prefix}<time datetime="{stamp}">{label}</time></a>')


def project(repo, data, name, suites):
    url = github_url(repo)
    star = (f'<a class="star" href="{url}" aria-label="Star {escape(name)} on GitHub" '
            f'title="Open this project on GitHub to star it">{icon("star")}Star</a>')
    last = commit_link(tip(repo, data))
    if "components" in data:
        parts = data["components"]
        checked = [p["ci"] for p in parts.values() if p["ci"]["state"] != "none"]
        passed = sum(c["state"] == "passed" for c in checked)
        status = (f'{passed}/{len(checked)} CI passed' if checked else 'No build')
        color = next((s for s in ("failed","running","incomplete","passed")
                      if any(c["state"] == s for c in checked)), "none")
        steps = sum(c["steps"] for c in checked)
        tests = label(steps, "test step") if steps else label(sum(c["jobs"] for c in checked), "CI job")
        stats = (f'<div class="stats">{star}<span class="state {color}">{status}</span>'
                 f'<span>{icon("lines")}{data["lines"]:,} lines</span><span>{icon("test")}{tests}</span></div>')
        links = " · ".join(f'<a href="{github_url(key)}/actions">{key.removeprefix("hsync-").title()}</a>'
                           for key in parts if key != "hsync")
        row = (f'<tr><th scope="row"><a href="./hsync/#docs">HSYNC · {len(parts)} repos</a></th>'
               f'<td>{data["commits"]:,}</td><td>{data["lines"]:,}</td><td>{last}</td><td>{data["releases"]:,}</td>'
               f'<td>{data["downloads"]:,}</td><td>{status}</td><td>{links}</td></tr>')
        return stats, row
    ci, sha = data["ci"], data["sha"]
    state = ci["state"]
    revision = ci.get("revision")
    title = STATES[state]
    if revision and revision != sha:
        title = "Last " + title
    status = f'<span class="state {state}">{title}</span>'
    checks = f"{url}/actions/runs/{ci['evidence']}" if revision else url + "/actions"
    badge = (f'<a class="check" href="{checks}" title="View the GitHub Actions run">{status}</a>'
             if revision else status)
    # A verified suite belongs to one specific job. An unrelated build or a
    # different revision must never inherit the old test count.
    suite = suites.get(repo)
    if (suite and suite["sha"] == sha and suite["run"] in ci.get("runs", [])
            and suite["job"] in ci["successful_jobs"]):
        test = f'{suite["passed"]:,} {escape(suite["kind"])} tests'
        detail = escape(suite["suite"])
        evidence = f'{url}/actions/runs/{suite["run"]}/job/{suite["job"]}'
        report = f'<a href="{evidence}">{test} · {detail}</a>'
    elif ci["steps"] or ci["jobs"]:
        test = (label(ci["steps"], "test step") if ci["steps"] else label(ci["jobs"], "CI job"))
        report = f'<a href="{url}/actions">{test}</a>'
    else:
        test = label(data["commits"], "commit")
        report = "—"
    downloads = label(data["downloads"], "download") if data["releases"] else "No releases"
    stats = (f'<div class="stats">{star}{badge}<span>{icon("downloads")}{downloads}</span>'
             f'<span>{icon("test" if report != "—" else "commits")}{test}</span></div>')
    row = (f'<tr><th scope="row"><a href="{url}">{escape(name)}</a></th>'
           f'<td><a href="{url}/commits/{sha}/">{data["commits"]:,}</a></td>'
           f'<td><a href="{url}/tree/{sha}">{data["lines"]:,}</a></td>'
           f'<td>{last}</td>'
           f'<td><a href="{url}/releases">{data["releases"]:,}</a></td>'
           f'<td>{data["downloads"]:,}</td><td><a href="{checks}">{status}</a></td>'
           f'<td>{report}</td></tr>')
    return stats, row


def totals(snapshot, rows):
    entries = snapshot["projects"].values()
    blocks = []
    for key, caption in LABELS.items():
        number = sum(item[key] for item in entries)
        blocks.append(f'<span class="metric">{icon(key)}<span><b>{number:,}</b>{caption}</span></span>')
    latest = max(tip(repo, item) for repo, item in snapshot["projects"].items())
    stamp = snapshot["updated"]
    day = datetime.fromisoformat(latest[0]).strftime("%d %b")
    blocks.append(f'<span class="metric" title="{escape(latest[1])} · {latest[0]}">{icon("clock")}'
                  f'<span><time id="last-commit" datetime="{latest[0]}">{day}</time>Last commit</span></span>')
    date = datetime.fromisoformat(stamp).strftime("%d %b %Y")
    return f'''<!-- totals -->
<details class="activity counters">
<summary>
{chr(10).join(blocks)}
<span class="updated"><span><strong>{len(entries)} projects</strong><time datetime="{stamp}">{date}</time></span>{icon("expand")}</span>
</summary>
<div class="breakdown">
<p class="tip">Latest commit · {commit_link(latest, show_repo=True)}</p>
<div class="scroll" role="region" aria-label="Statistics by project" tabindex="0">
<table aria-label="Project totals and build results">
<thead><tr><th scope="col">Project</th><th scope="col">Commits</th><th scope="col">Lines of code</th><th scope="col">Last commit</th><th scope="col">Releases</th><th scope="col">Downloads</th><th scope="col">Build</th><th scope="col">Test results</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody></table></div>
<p>Totals cover all {len(entries)} projects, including inherited fork history. HSYNC combines its overview and four component repositories. Lines of code cover source and tests on the default branches. We exclude recognized comments, blank lines, known libraries and generated bundles.</p>
<p>Releases include public prereleases. Downloads count individual release assets. A project can have several downloads per user.</p>
<p>CI covers builds triggered by pushes or started manually. “Last CI” indicates an earlier revision. A test count covers the linked suite on one runner. Other projects show completed test steps or CI jobs. A suite can pass while another part of the build fails.</p>
<p>Measured {date} at {stamp[11:16]} UTC · <a href="https://github.com/fantuz/fantuz.github.io/blob/main/README.md">Counting method</a></p>
</div>
</details>
<!-- /totals -->'''


TRAFFIC = [
    ("clones", "clones", "count", "Clones"),
    ("cloners", "clones", "unique", "Unique cloners"),
    ("views", "views", "count", "Page views"),
    ("visitors", "views", "unique", "Unique visitors"),
]


def traffic_panel(projects, reports):
    repos = repositories(projects)
    available = [reports[k] for k in repos if reports.get(k)]
    dates = sorted({item["captured"] for item in available})
    def date_label(stamp):
        return datetime.fromisoformat(stamp).strftime("%d %b %Y")
    captured = date_label(dates[0]) if dates else "Unavailable"
    if dates and dates[0][:10] != dates[-1][:10]:
        captured += " – " + date_label(dates[-1])
    coverage = f"{len(available)} of {len(repos)} repositories"
    stats, headers = [], []
    for symbol, source, key, title in TRAFFIC:
        total = sum(report[source][key] for report in available)
        value = f"{total:,}" if available else "—"
        stats.append(f'<span class="metric">{icon(symbol)}<span><strong>{value}</strong>'
                     f'{title}{"*" if key == "unique" else ""}</span></span>')
        headers.append(f'<th scope="col">{title}</th>')
    rows = []
    for repo in sorted(repos, key=lambda k: -(reports[k]["views"]["count"] if reports.get(k) else -1)):
        data = reports.get(repo)
        name = f'<th scope="row"><a href="{github_url(repo)}">{escape(repo)}</a></th>'
        if not data:
            rows.append(f'<tr>{name}<td colspan="6">No traffic report</td></tr>')
            continue
        cells = "".join(f'<td>{data[source][key]:,}</td>' for _, source, key, _ in TRAFFIC)
        days = [data[k]["last"] for k in ("clones", "views")]
        through = [date_label(day) if day else "—" for day in days]
        last = through[0] if days[0] == days[1] else " / ".join(through)
        rows.append(f'<tr>{name}{cells}<td>{last}</td><td>{date_label(data["captured"])}</td></tr>')
    return f'''<details id="traffic" class="traffic counters">
<summary>
<span class="traffic-label">GitHub traffic<small>14 days per repo</small></span>
{chr(10).join(stats)}
<span class="updated"><span><strong>{coverage if len(available) != len(repos) else "Collected"}</strong>{captured}</span>{icon("expand")}</span>
</summary>
<div class="breakdown">
<p>These figures cover GitHub repository page views and full clones. They exclude visits to this portfolio.</p>
<p>* Each repository counts its own unique visitors and cloners. Someone visiting three repositories counts three times in the total.</p>
<p>Coverage · {coverage}. Each row uses GitHub’s 14-day report. The last reported day can vary by repository and by metric. Dates are UTC.</p>
<div class="scroll" role="region" tabindex="0" aria-label="Repository traffic">
<table aria-label="GitHub traffic by repository">
<thead><tr><th scope="col">Repository</th>{"".join(headers)}<th scope="col">Last day · clones / views</th><th scope="col">Collected</th></tr></thead>
<tbody>{chr(10).join(rows)}</tbody>
</table></div>
</div></details>'''


def render(html, snapshot, suites, reports):
    cards = CARD.findall(html)
    if not cards or len(set(cards)) != len(cards) or set(cards) != set(snapshot["projects"]):
        raise ValueError("Snapshot and gallery disagree")
    rows, names = [], {}
    stop = datetime.fromisoformat(snapshot["updated"]).date()
    def decorate(match):
        card = match[0]
        repo = CARD.match(card)[1]
        title = re.search(r"<h3>([^<]+)", card)
        if not title:
            raise ValueError(repo + " needs a gallery heading")
        name = title[1]
        names[repo] = name
        stats, row = project(repo, snapshot["projects"][repo], name, suites)
        rows.append(row)
        card, count = re.subn(r'</p>(?:<div class="stats">.*?</div>)?',
                              lambda _: "</p>" + stats, card)
        if count != 1:
            raise ValueError(repo + " needs exactly one gallery description")
        extra = resources(repo, snapshot["projects"][repo], stop)
        return re.sub(r'(?:<div class="extras">.*?</div>)?</article>$',
                      lambda _: extra + '</article>', card)
    page = re.sub(r"<article\b.*?</article>", decorate, html, flags=re.S)
    summary = totals(snapshot, rows).replace("<!-- /totals -->",
        traffic_panel(snapshot["projects"], reports) + "\n<!-- /totals -->")
    page, count = re.subn(r"<!-- totals -->.*?<!-- /totals -->", lambda _: summary,
                          page, flags=re.S)
    if count != 1 or len(rows) != len(cards):
        raise ValueError("Missing totals or project cards")
    page, count = re.subn(r"<!-- insights -->.*?<!-- /insights -->",
                          lambda _: sections(snapshot, names), page, flags=re.S)
    if count != 1:
        raise ValueError("Missing insights")
    return page


if __name__ == "__main__":
    snapshot = json.loads((ROOT / "_metrics.json").read_text("utf-8"))
    suites = json.loads((ROOT / "scripts/suites.json").read_text("utf-8"))
    reports = json.loads((ROOT / "_traffic.json").read_text("utf-8"))
    output = render((ROOT / "index.html").read_text("utf-8"), snapshot, suites, reports)
    site = ROOT / "_site"
    site.mkdir(exist_ok=True)
    (site / "index.html").write_text(output, "utf-8", newline="\n")
    for asset in ("favicon.ico", "Massimiliano-Fantuzzi-CV.pdf"):
        shutil.copyfile(ROOT / asset, site / asset)
    (site / "SDR-revival").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "SDR-revival/index.html", site / "SDR-revival/index.html")
