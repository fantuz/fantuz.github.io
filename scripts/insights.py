"""Static portfolio navigation, activity and package information."""
from collections import Counter
from datetime import date, timedelta
from html import escape
import json
from urllib.parse import quote


def history(data, stop):
    return [data["activity"].get((stop - timedelta(days=i)).isoformat(), 0)
            for i in reversed(range(365))]


def sparkline(data, stop):
    counts = history(data, stop)[-90:]
    weeks = [sum(counts[i:i+7]) for i in range(0, 90, 7)]
    peak = max(1, max(weeks))
    bars = "".join(f'<path d="M{i*6+2} 20v-{max(1, round(18*(n/peak)**.5))}" '
                   f'opacity="{1 if n else .35}"/>' for i,n in enumerate(weeks))
    title = f'{sum(weeks):,} commits in the last 90 days'
    return (f'<svg class="spark" role="img" aria-label="{title}" width="78" height="22" '
            f'viewBox="0 0 78 22" stroke="currentColor" stroke-width="4"><title>{title}</title>{bars}</svg>')


def tag_url(repo, tag):
    return "https://github.com/fantuz/" + repo + "/releases/tag/" + quote(tag, safe="")


PLATFORMS = {
    "Windows": (("windows", "win64", "win32", ".exe", ".msi"),
                "M1 3l6-1v6H1zm7-1 7-1v7H8zM1 9h6v6l-6-1zm7 0h7v7l-7-1z"),
    "macOS": (("darwin", "macos", ".dmg"),
              "M9 4Q9 1 12 0Q12 3 9 4M13 6Q10 9 14 12C11 19 10 14 8 15S4 17 2 10Q1 3 7 5C9 6 11 3 13 6Z"),
    "Linux": (("linux", ".rpm", ".deb", ".appimage"),
              "M1 1H15V15H1ZM2 2V14H14V2ZM4 5L7 8L4 11L3 10L5 8L3 6ZM8 10H12V11H8Z"),
}


def platforms(item):
    files = " ".join(item.get("stable_assets", [])).lower()
    return [name for name, (patterns, _) in PLATFORMS.items() if any(p in files for p in patterns)]


def resources(repo, data, stop):
    tag = data["stable"]
    if tag:
        label = f'<a href="{tag_url(repo, tag)}">{escape(tag)}</a>'
    elif data.get("components"):
        label = f'<a href="./{repo}/#docs">4 components</a>'
    else:
        label = f'<a href="https://github.com/fantuz/{repo}">Source ↗</a>'
    badges = "".join(f'<svg width="14" height="14" viewBox="0 0 16 16" role="img" aria-label="{os}">'
                     f'<title>{os}</title><path d="{PLATFORMS[os][1]}" fill="currentColor" fill-rule="evenodd"/></svg>'
                     for os in platforms(data))
    return (f'<div class="extras">{label}{badges}{sparkline(data,stop)}'
            f'<span>{sum(history(data,stop)[-90:]):,} commits · 90d</span></div>')


def disclosure(anchor, title, hint, inside):
    return (f'<details class="insight" id="{anchor}"><summary><span>{title}</span>'
            f'<small>{hint}</small></summary><div class="inner">{inside}</div></details>')


def activity(projects, names, stop):
    rows = {key: [history(item, stop), item["recent"]] for key, item in projects.items()}
    combined = [sum(values) for values in zip(*(v[0] for v in rows.values()))]
    recent = sum(v[1] for v in rows.values())
    active = sum(bool(sum(v[0][-30:])) for v in rows.values())
    start = stop - timedelta(days=364)
    selectors = ''.join(f'<option value="{key}">{escape(name)}</option>' for key, name in names.items())
    heat = ['<i aria-hidden="true"></i>'] * start.weekday()
    months = []
    for i, count in enumerate(combined):
        day = start + timedelta(days=i)
        if day.day == 1 and i < 350:
            months.append(f'<span style="left:{100*(i+start.weekday())//7/53:.2f}%">{day:%b}</span>')
        level = sum(count >= t for t in [1, 5, 20, 60])
        heat.append(f'<span data-level="{level}" title="{day} · {count} commits"></span>')
    data = json.dumps(rows, separators=(",", ":")).replace("<", "\\u003c")
    html = f'''<div class="heat-head"><p>Default branch commits · {start:%d %b %Y} – {stop:%d %b %Y} UTC</p>
    <label hidden id="scope-label">Project <select id="scope"><option value="all">All projects</option>{selectors}</select></label></div>
    <div class="facts"><span><strong id="year-count">{sum(combined):,}</strong> commits in 365 days</span>
    <span><strong id="month-count">{sum(combined[-30:]):,}</strong> commits in 30 days</span>
    <span><strong id="recent-count">{recent:,}</strong> releases in 30 days</span>
    <span><strong id="day-count">{sum(bool(n) for n in combined)}</strong> active days</span></div>
    <div class="heat-scroll"><div class="months" aria-hidden="true">{''.join(months)}</div>
    <div class="heat" id="heat" data-start="{start}" role="img" aria-label="Daily commits. Each column is one week, starting on Monday.">{''.join(heat)}</div></div>
    <div class="heat-foot"><output id="reading">{active} of {len(projects)} projects active in 30 days</output>
    <span>Less <i data-level="0"></i><i data-level="1"></i><i data-level="2"></i><i data-level="3"></i><i data-level="4"></i> More</span></div>
    <label class="scrub" hidden>Inspect day <input id="day" type="range" min="0" max="364" value="364"></label>
    <script type="application/json" id="annual">{data}</script>'''
    return disclosure("activity", "Development activity", f"{sum(combined[-30:]):,} commits in 30 days", html)


def releases(projects, names):
    entries = sorted((r for p in projects.values() for r in p["latest"]),
                     key=lambda r: r["date"], reverse=True)[:5]
    rows = []
    for row in entries:
        repo, tag = row["repo"], row["tag"]
        url = tag_url(repo, tag)
        label = names.get(repo, repo)
        files = []
        for asset in row["assets"]:
            link = f'https://github.com/fantuz/{repo}/releases/download/{quote(tag, safe="")}/{quote(asset, safe="")}'
            files.append(f'<a href="{link}">{escape(asset)}</a>')
        links = (f'<details class="downloads"><summary>Downloads ({len(files)})</summary><div>{"".join(files)}</div></details>'
                 if files else f'<a href="{url}">Source archives ↗</a>')
        preview = ' <em>Pre-release</em>' if row["preview"] else ""
        rows.append(f'<div class="release"><time datetime="{row["date"]}">{date.fromisoformat(row["date"][:10]):%d %b %Y}</time>'
                    f'<div><strong>{escape(label)}</strong> {escape(tag)}{preview}</div><a href="{url}">Release notes ↗</a>{links}</div>')
    return disclosure("releases", "Latest releases", "Five newest publications", ''.join(rows))


def technology(projects, names):
    counts = Counter()
    repos = []
    for key, item in projects.items():
        counts.update(item["languages"])
        repos.extend(item.get("components", {key:item}).values())
    languages = counts.most_common(7)
    total = sum(counts.values())
    other = total - sum(n for _, n in languages)
    if other:
        languages.append(("Other", other))
    colors = ["#d24322","#1e58a8","#17865b","#8157a0","#edba30","#d65491","#096575","#85857c"]
    legend, bar = [], []
    for (language, n), color in zip(languages, colors):
        name = escape(language)
        percent = f"{100*n/total:.1f}%"
        bar.append(f'<span title="{name} · {n:,} lines" style="flex:{n};background:{color}"></span>')
        legend.append(f'<li><i style="background:{color}"></i>{name} <strong>{percent}</strong> · {n:,} lines</li>')
    package_rows = []
    for key, item in projects.items():
        systems = platforms(item)
        if systems:
            package_rows.append(f'<li><a href="{tag_url(key,item["stable"])}">{escape(names[key])} ↗</a><span>{" · ".join(systems)}</span></li>')
    html = f'''<div class="facts"><span><strong>{len(repos)}</strong> repositories</span>
    <span><strong>{sum(r["fork"] for r in repos)}</strong> upstream forks</span>
    <span><strong>{sum(r["stars"] for r in repos):,}</strong> stars</span>
    <span><strong>{sum(r["forks"] for r in repos):,}</strong> forks by others</span></div>
    <div class="tech"><div><h3>Source by language</h3><div class="language-bar">{''.join(bar)}</div>
    <ul>{''.join(legend)}</ul></div><div><h3>Desktop releases</h3>
    <p>Platforms identified in the latest stable release assets. Open a release for architecture and installation details.</p>
    <ul class="systems">{''.join(package_rows)}</ul></div></div>'''
    return disclosure("technology","Technology stack", f"{len(counts)} languages · {len(repos)} repositories", html)


def sections(snapshot, names):
    projects = snapshot["projects"]
    stop = date.fromisoformat(snapshot["updated"][:10])
    return ('<!-- insights -->\n<section id="insights" aria-label="Portfolio insights">\n'
            + activity(projects, names, stop) + "\n" + releases(projects, names) + "\n"
            + technology(projects, names) + "\n</section>\n<!-- /insights -->")
