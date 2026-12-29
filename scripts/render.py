"""Render the latest complete measurements directly into the static homepage."""
from datetime import datetime
from html import escape
import json
import re
import shutil

from metrics import CARD, ROOT, github_url
from insights import resources, sections
from traffic import public_reports, repositories
from languages import EN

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


def singular(count, lang):
    return count == 1 or (count == 0 and lang.code == "fr")


def label(count, noun, lang=EN):
    key = "{n} " + noun + ("" if singular(count, lang) else "s")
    return lang(key, n=lang.number(count))


SUITES = {"Workstation", "Linux quality", "Linux with ALSA", "Source checks",
          "Ubuntu 3.11", "Scheduler", "Application and fixtures", "Sanitizer integration"}


def tip(repo, data):
    parts = data.get("components", {repo: data})
    slug, record = max(parts.items(), key=lambda part: part[1]["committed"])
    return record["committed"], slug, record["sha"]


def commit_link(latest, *, lang=EN):
    stamp, slug, sha = latest
    label = lang.date(datetime.fromisoformat(stamp), "%d %b %Y · %H:%M UTC")
    return (f'<a href="{escape(github_url(slug))}/commit/{sha}" title="{escape(slug)} · {sha[:8]}">'
            f'<time datetime="{stamp}">{label}</time></a>')


def project(repo, data, name, suites, lang=EN):
    url = escape(github_url(repo))
    star_label = lang("Star {name} on GitHub", name=escape(name))
    star = (f'<a class="star" href="{url}" aria-label="{star_label}" '
            f'title="{lang("Open this project on GitHub to star it")}">{icon("star")}{lang("Star")}</a>')
    last = commit_link(tip(repo, data), lang=lang)
    if "components" in data:
        parts = data["components"]
        checked = [p["ci"] for p in parts.values() if p["ci"]["state"] != "none"]
        passed = sum(c["state"] == "passed" for c in checked)
        if checked:
            pattern = "{passed}/1 CI passed" if len(checked) == 1 else "{passed}/{total} CI passed"
            status = lang(pattern, passed=lang.number(passed), total=lang.number(len(checked)))
        else:
            status = lang("No build")
        color = next((s for s in ("failed","running","incomplete","passed")
                      if any(c["state"] == s for c in checked)), "none")
        steps = sum(c["steps"] for c in checked)
        tests = label(steps, "test step", lang) if steps else label(sum(c["jobs"] for c in checked), "CI job", lang)
        stats = (f'<div class="stats">{star}<span class="state {color}">{status}</span>'
                 f'<span>{icon("lines")}{label(data["lines"], "line", lang)}</span><span>{icon("test")}{tests}</span></div>')
        links = []
        for key in parts:
            if key != "hsync":
                title = key.removeprefix("hsync-").title()
                caption = lang(title) if title in {"Desktop", "Client", "Server", "Common"} else title
                links.append(f'<a href="{escape(github_url(key))}/actions">{escape(caption)}</a>')
        links = " · ".join(links)
        row = (f'<tr><th scope="row"><a href="./hsync/#docs">HSYNC · {label(len(parts), "repo", lang)}</a></th>'
               f'<td>{lang.number(data["commits"])}</td><td>{lang.number(data["lines"])}</td><td>{last}</td><td>{lang.number(data["releases"])}</td>'
               f'<td>{lang.number(data["downloads"])}</td><td>{status}</td><td>{links}</td></tr>')
        return stats, row
    ci, sha = data["ci"], data["sha"]
    state = ci["state"]
    revision = ci.get("revision")
    title = STATES[state]
    if state != "none" and revision and revision != sha:
        title = "Last " + title
    status = f'<span class="state {state}">{lang(title)}</span>'
    checks = f"{url}/actions/runs/{ci['evidence']}" if revision else url + "/actions"
    badge = (f'<a class="check" href="{checks}" title="{lang("View the GitHub Actions run")}">{status}</a>'
             if revision else status)
    # A verified suite belongs to one specific job. An unrelated build or a
    # different revision must never inherit the old test count.
    suite = suites.get(repo)
    if (suite and suite["sha"] == sha and suite["run"] in ci.get("runs", [])
            and suite["job"] in ci["successful_jobs"]):
        count = suite["passed"]
        pattern = "{n} {kind} test" if singular(count, lang) else "{n} {kind} tests"
        test = lang(pattern, n=lang.number(count), kind=escape(suite["kind"]))
        detail = suite["suite"]
        detail = escape(lang(detail) if detail in SUITES else detail)
        evidence = f'{url}/actions/runs/{suite["run"]}/job/{suite["job"]}'
        report = f'<a href="{evidence}">{test} · {detail}</a>'
    elif ci["steps"] or ci["jobs"]:
        test = (label(ci["steps"], "test step", lang) if ci["steps"] else label(ci["jobs"], "CI job", lang))
        report = f'<a href="{url}/actions">{test}</a>'
    else:
        test = label(data["commits"], "commit", lang)
        report = "—"
    downloads = label(data["downloads"], "download", lang) if data["releases"] else lang("No releases")
    stats = (f'<div class="stats">{star}{badge}<span>{icon("downloads")}{downloads}</span>'
             f'<span>{icon("test" if report != "—" else "commits")}{test}</span></div>')
    row = (f'<tr><th scope="row"><a href="{url}">{escape(name)}</a></th>'
           f'<td><a href="{url}/commits/{sha}/">{lang.number(data["commits"])}</a></td>'
           f'<td><a href="{url}/tree/{sha}">{lang.number(data["lines"])}</a></td>'
           f'<td>{last}</td>'
           f'<td><a href="{url}/releases">{lang.number(data["releases"])}</a></td>'
           f'<td>{lang.number(data["downloads"])}</td><td><a href="{checks}">{status}</a></td>'
           f'<td>{report}</td></tr>')
    return stats, row


def totals(snapshot, rows, lang=EN):
    entries = snapshot["projects"].values()
    blocks = []
    for key, caption in LABELS.items():
        number = sum(item[key] for item in entries)
        blocks.append(f'<span class="metric"><span>{icon(key)}{lang(caption)}</span>'
                      f'<b>{lang.number(number)}</b></span>')
    latest = max(tip(repo, item) for repo, item in snapshot["projects"].items())
    stamp = snapshot["updated"]
    committed, slug, revision = latest
    day = lang.date(datetime.fromisoformat(committed), "%d %b %Y")
    date = lang.date(datetime.fromisoformat(stamp), "%d %b %Y")
    return f'''<!-- totals -->
<div class="bar"><h2 id="stats-title">{lang("Repository activity")}</h2>
<a class="commit-age" href="{escape(github_url(slug))}/commit/{revision}" title="{escape(slug)} · {committed}">
{icon("clock")}{lang("Last commit")} <time id="last-commit" datetime="{committed}">{day}</time><span aria-hidden="true">↗</span></a></div>
<details class="activity counters">
<summary>
<span class="group-name">{lang("Code and releases")}<small>{label(len(entries), "project", lang)}</small></span>
{chr(10).join(blocks)}
</summary>
<div class="breakdown">
<p class="tip">{lang("Measured {date} at {time} UTC", date=date, time=stamp[11:16])} · <a href="https://github.com/fantuz/fantuz.github.io/blob/main/README.md">{lang("Counting method")}</a></p>
<div class="scroll" role="region" aria-label="{lang("Statistics by project")}" tabindex="0">
<table aria-label="{lang("Project totals and build results")}">
<thead><tr><th scope="col">{lang("Project")}</th><th scope="col">{lang("Commits")}</th><th scope="col">{lang("Lines of code")}</th><th scope="col">{lang("Last commit")}</th><th scope="col">{lang("Releases")}</th><th scope="col">{lang("Downloads")}</th><th scope="col">{lang("Build")}</th><th scope="col">{lang("Test results")}</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody></table></div>
<p>{lang("Totals cover all {n} projects, including inherited fork history. HSYNC combines its overview and four component repositories. Lines of code cover source and tests on the default branches. We exclude recognized comments, blank lines, known libraries and generated bundles.", n=lang.number(len(entries)))}</p>
<p>{lang("Releases include public prereleases. Downloads count individual release assets. A project can have several downloads per user.")}</p>
<p>{lang("CI covers builds triggered by pushes or started manually. “Last CI” indicates an earlier revision. A test count covers the linked suite on one runner. Other projects show completed test steps or CI jobs. A suite can pass while another part of the build fails.")}</p>
</div>
</details>
<!-- /totals -->'''


TRAFFIC = [
    ("clones", "clones", "count", "Clones"),
    ("cloners", "clones", "unique", "Unique cloners"),
    ("views", "views", "count", "Page views"),
    ("visitors", "views", "unique", "Unique visitors"),
]


def collection_time(stamp, lang):
    day = lang.date(datetime.fromisoformat(stamp), "%d %b %Y")
    return f'<time datetime="{stamp}">{day}<span>{stamp[11:16]} UTC</span></time>'


def traffic_panel(projects, reports, lang=EN, *, measured=None):
    repos = repositories(projects)
    available = [reports[k] for k in repos if reports.get(k)]
    dates = sorted({item["captured"] for item in available})
    def date_label(stamp):
        return lang.date(datetime.fromisoformat(stamp), "%d %b %Y")
    captured = collection_time(dates[0], lang) if dates else lang("Unavailable")
    if len(dates) > 1:
        captured = lang("Multiple dates")
    saved = sum(1 for report in available if measured and report["captured"] < measured)
    status = lang("Collected")
    notice = ""
    if saved:
        status = lang("Saved report" if saved == len(available) else "Partly saved")
        notice = '<p class="saved-note">' + lang(
            "Saved reports for {n} of {total} repositories. See collection times below.",
            n=lang.number(saved), total=lang.number(len(repos))) + '</p>'
    amount = len(available) if lang.code == "fr" else len(repos)
    pattern = "{n} of {total} repository" if singular(amount, lang) else "{n} of {total} repositories"
    coverage = lang(pattern, n=lang.number(len(available)), total=lang.number(len(repos)))
    if len(available) != len(repos):
        status = coverage
    warning = f'<small class="saved-note">{status}</small>' if saved or len(available) != len(repos) else ""
    stats, headers = [], []
    for symbol, source, key, title in TRAFFIC:
        total = sum(report[source][key] for report in available)
        title = lang(title)
        value = lang.number(total) if available else "—"
        stats.append(f'<span class="metric"><span>{icon(symbol)}{title}{"*" if key == "unique" else ""}</span>'
                     f'<strong>{value}</strong></span>')
        headers.append(f'<th scope="col">{title}</th>')
    rows = []
    for repo in sorted(repos, key=lambda k: -(reports[k]["views"]["count"] if reports.get(k) else -1)):
        data = reports.get(repo)
        name = f'<th scope="row"><a href="{escape(github_url(repo))}">{escape(repo)}</a></th>'
        if not data:
            rows.append(f'<tr>{name}<td colspan="6">{lang("No traffic report")}</td></tr>')
            continue
        cells = "".join(f'<td>{lang.number(data[source][key])}</td>' for _, source, key, _ in TRAFFIC)
        days = [data[k]["last"] for k in ("clones", "views")]
        through = [date_label(day) if day else "—" for day in days]
        last = through[0] if days[0] == days[1] else " / ".join(through)
        rows.append(f'<tr>{name}{cells}<td>{last}</td><td>{collection_time(data["captured"], lang)}</td></tr>')
    return f'''<details id="traffic" class="traffic counters">
<summary>
<span class="group-name">{lang("GitHub traffic")}<small>{lang("14 days per repo")}</small>{warning}</span>
{chr(10).join(stats)}
</summary>
<div class="breakdown">
<p class="tip">{status} · {captured}</p>
{notice}<p>{lang("These figures cover GitHub repository page views and full clones. They exclude visits to this portfolio.")}</p>
<p>{lang("Each report covers a rolling 14-day window. Counts can fall as older days drop out.")}</p>
<p>{lang("* Each repository counts its own unique visitors and cloners. Someone visiting three repositories counts three times in the total.")}</p>
<p>{lang("Coverage · {coverage}. Each row uses GitHub’s 14-day report. The last reported day can vary by repository and by metric. Dates are UTC.", coverage=coverage)}</p>
<div class="scroll" role="region" tabindex="0" aria-label="{lang("Repository traffic")}">
<table aria-label="{lang("GitHub traffic by repository")}">
<thead><tr><th scope="col">{lang("Repository")}</th>{"".join(headers)}<th scope="col">{lang("Last day · clones / views")}</th><th scope="col">{lang("Collected")}</th></tr></thead>
<tbody>{chr(10).join(rows)}</tbody>
</table></div>
</div></details>'''


def render(html, snapshot, suites, reports, lang=EN):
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
        stats, row = project(repo, snapshot["projects"][repo], name, suites, lang=lang)
        rows.append(row)
        card, count = re.subn(r'</p>(?:<div class="stats">.*?</div>)?',
                              lambda _: "</p>" + stats, card)
        if count != 1:
            raise ValueError(repo + " needs exactly one gallery description")
        extra = resources(repo, snapshot["projects"][repo], stop, lang=lang)
        return re.sub(r'(?:<div class="extras">.*?</div>)?</article>$',
                      lambda _: extra + '</article>', card)
    page = re.sub(r"<article\b.*?</article>", decorate, html, flags=re.S)
    summary = totals(snapshot, rows, lang=lang).replace("<!-- /totals -->",
        traffic_panel(snapshot["projects"], reports, lang=lang, measured=snapshot["updated"]) + "\n<!-- /totals -->")
    page, count = re.subn(r"<!-- totals -->.*?<!-- /totals -->", lambda _: summary,
                          page, flags=re.S)
    if count != 1 or len(rows) != len(cards):
        raise ValueError("Missing totals or project cards")
    page, count = re.subn(r"<!-- insights -->.*?<!-- /insights -->",
                          lambda _: sections(snapshot, names, lang=lang), page, flags=re.S)
    if count != 1:
        raise ValueError("Missing insights")
    return page


if __name__ == "__main__":
    from homepage import homepage
    from seo import add_metadata
    from languages import LANGUAGES

    snapshot = json.loads((ROOT / "_metrics.json").read_text("utf-8"))
    suites = json.loads((ROOT / "scripts/suites.json").read_text("utf-8"))
    reports = json.loads((ROOT / "_traffic.json").read_text("utf-8"))
    source = (ROOT / "index.html").read_text("utf-8")
    site = ROOT / "_site"
    site.mkdir(exist_ok=True)
    summary = public_reports(snapshot["projects"], reports)
    (site / "traffic.json").write_text(json.dumps(summary, indent=2) + "\n", "utf-8", newline="\n")
    for lang in LANGUAGES:
        output = add_metadata(render(homepage(source, lang), snapshot, suites, reports, lang), lang)
        (site / lang.page).write_text(output, "utf-8", newline="\n")
        shutil.copyfile(ROOT / lang.cv, site / lang.cv)
    for filename in ("favicon.ico", "social-card.png", "robots.txt", "sitemap.xml",
                     "googlec1debb472ff377e9.html"):
        shutil.copyfile(ROOT / filename, site / filename)
    (site / "SDR-revival").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "SDR-revival/index.html", site / "SDR-revival/index.html")
