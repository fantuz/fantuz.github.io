"""Render the latest complete measurements directly into the static homepage."""
from datetime import datetime
from html import escape
import json
import re
import shutil

from metrics import CARD, ROOT, github_url
from insights import resources, sections

ICONS = {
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


def project(repo, data, name, suites):
    url = github_url(repo)
    if "components" in data:
        parts = data["components"]
        checked = [p["ci"] for p in parts.values() if p["ci"]["state"] != "none"]
        passed = sum(c["state"] == "passed" for c in checked)
        status = (f'{passed}/{len(checked)} CI passed' if checked else 'No build')
        color = next((s for s in ("failed","running","incomplete","passed")
                      if any(c["state"] == s for c in checked)), "none")
        steps = sum(c["steps"] for c in checked)
        tests = label(steps, "test step") if steps else label(sum(c["jobs"] for c in checked), "CI job")
        stats = (f'<div class="stats"><span class="state {color}">{status}</span>'
                 f'<span>{icon("lines")}{data["lines"]:,} lines</span><span>{icon("test")}{tests}</span></div>')
        links = " · ".join(f'<a href="{github_url(key)}/actions">{key.removeprefix("hsync-").title()}</a>'
                           for key in parts if key != "hsync")
        row = (f'<tr><th scope="row"><a href="./hsync/#docs">HSYNC · {len(parts)} repos</a></th>'
               f'<td>{data["commits"]:,}</td><td>{data["lines"]:,}</td><td>{data["releases"]:,}</td>'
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
    stats = (f'<div class="stats">{status}<span>{icon("downloads")}{downloads}</span>'
             f'<span>{icon("test" if report != "—" else "commits")}{test}</span></div>')
    row = (f'<tr><th scope="row"><a href="{url}">{escape(name)}</a></th>'
           f'<td><a href="{url}/commits/{sha}/">{data["commits"]:,}</a></td>'
           f'<td><a href="{url}/tree/{sha}">{data["lines"]:,}</a></td>'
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
    stamp = snapshot["updated"]
    date = datetime.fromisoformat(stamp).strftime("%d %b %Y")
    return f'''<!-- totals -->
<details class="activity">
<summary>
{chr(10).join(blocks)}
<span class="updated"><span><strong>{len(entries)} projects</strong><time datetime="{stamp}">{date}</time></span>{icon("expand")}</span>
</summary>
<div class="breakdown">
<div class="scroll" role="region" aria-label="Statistics by project" tabindex="0">
<table aria-label="Project totals and build results">
<thead><tr><th scope="col">Project</th><th scope="col">Commits</th><th scope="col">Lines of code</th><th scope="col">Releases</th><th scope="col">Downloads</th><th scope="col">Build</th><th scope="col">Test results</th></tr></thead>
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


def render(html, snapshot, suites):
    cards = CARD.findall(html)
    if not cards or len(set(cards)) != len(cards) or set(cards) != set(snapshot["projects"]):
        raise ValueError("Snapshot and gallery disagree")
    rows, names = [], {}
    stop = datetime.fromisoformat(snapshot["updated"]).date()
    def decorate(match):
        card = match[0]
        repo = CARD.match(card)[1]
        name = re.search(r"<h2>([^<]+)", card)[1]
        names[repo] = name
        stats, row = project(repo, snapshot["projects"][repo], name, suites)
        rows.append(row)
        card, count = re.subn(r'</h2>(?:<div class="stats">.*?</div>)?', "</h2>" + stats, card)
        if count != 1:
            raise ValueError(repo + " needs exactly one title")
        extra = resources(repo, snapshot["projects"][repo], stop)
        return re.sub(r'(?:<div class="extras">.*?</div>)?</article>$',
                      lambda _: extra + '</article>', card)
    page = re.sub(r"<article\b.*?</article>", decorate, html, flags=re.S)
    page, count = re.subn(r"<!-- totals -->.*?<!-- /totals -->", lambda _: totals(snapshot, rows),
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
    output = render((ROOT / "index.html").read_text("utf-8"), snapshot, suites)
    site = ROOT / "_site"
    site.mkdir(exist_ok=True)
    (site / "index.html").write_text(output, "utf-8", newline="\n")
    shutil.copyfile(ROOT / "favicon.ico", site / "favicon.ico")
    (site / "SDR-revival").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "SDR-revival/index.html", site / "SDR-revival/index.html")
