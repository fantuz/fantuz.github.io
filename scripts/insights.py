"""Static portfolio navigation, activity and package information."""
from collections import Counter
from datetime import date, timedelta
from html import escape, unescape
import json
from urllib.parse import quote
from languages import EN
from metrics import github_url


def singular(lang, n):
    return n == 1 or (lang.code == "fr" and n == 0)


def counted(lang, n, one, many):
    return lang(one if singular(lang, n) else many, n=lang.number(n))


def fact(lang, n, one, many, key=None):
    label = lang(one if singular(lang, n) else many)
    # Project selection can change the grammatical number of a fact.
    attrs = (f' id="{key}-count" data-one="{escape(lang(one))}" data-many="{escape(lang(many))}"'
             if key else "")
    return f'<span><strong{attrs}>{lang.number(n)}</strong> {label}</span>'


def history(data, stop):
    return [data["activity"].get((stop - timedelta(days=i)).isoformat(), 0)
            for i in reversed(range(365))]


def sparkline(data, stop, lang=EN):
    counts = history(data, stop)[-90:]
    weeks = [sum(counts[i:i+7]) for i in range(0, 90, 7)]
    peak = max(1, max(weeks))
    bars = "".join(f'<path d="M{i*6+2} 20v-{max(1, round(18*(n/peak)**.5))}" '
                   f'opacity="{1 if n else .35}"/>' for i,n in enumerate(weeks))
    title = escape(counted(lang, sum(weeks), "{n} commit in the last 90 days", "{n} commits in the last 90 days"))
    return (f'<svg class="spark" role="img" aria-label="{title}" width="78" height="22" '
            f'viewBox="0 0 78 22" stroke="currentColor" stroke-width="4"><title>{title}</title>{bars}</svg>')


def tag_url(repo, tag):
    return github_url(repo) + "/releases/tag/" + quote(tag, safe="")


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


def resources(repo, data, stop, lang=EN):
    tag = data["stable"]
    if tag:
        label = f'<a href="{escape(tag_url(repo, tag))}">{escape(tag)}</a>'
    elif repo == "arduino-boat":
        # The tested firmware is a source tag, separate from the newer designs on main.
        source = lang("Firmware {tag}", tag="v0.2.0")
        label = f'<a href="{github_url(repo)}/tree/v0.2.0">{source}</a>'
    elif data.get("components"):
        components = sum(key != repo for key in data["components"])
        text = counted(lang, components, "{n} component", "{n} components")
        label = f'<a href="./{escape(repo)}/#docs">{text}</a>'
    else:
        label = f'<a href="{escape(github_url(repo))}">{lang("Source ↗")}</a>'
    badges = "".join(f'<svg width="14" height="14" viewBox="0 0 16 16" role="img" aria-label="{os}">'
                     f'<title>{os}</title><path d="{PLATFORMS[os][1]}" fill="currentColor" fill-rule="evenodd"/></svg>'
                     for os in platforms(data))
    text = counted(lang, sum(history(data, stop)[-90:]), "{n} commit · 90d", "{n} commits · 90d")
    return (f'<div class="extras">{label}{badges}{sparkline(data, stop, lang)}'
            f'<span>{text}</span></div>')


SYMBOLS = {
    "activity": "M3 12h4l3-9 4 18 3-9h4",
    "releases": "m12 2 9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5",
    "technology": "m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5",
}


def disclosure(anchor, title, hint, inside):
    symbol = (f'<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" '
              f'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
              f'<path d="{SYMBOLS[anchor]}"/></svg>')
    return (f'<details class="insight" id="{anchor}"><summary>{symbol}<span>{title}</span>'
            f'<small>{escape(hint)}</small></summary><div class="inner">{inside}</div></details>')


def activity(projects, names, stop, lang=EN):
    rows = {key: [history(item, stop), item["recent"]] for key, item in projects.items()}
    combined = [sum(values) for values in zip(*(v[0] for v in rows.values()))]
    recent = sum(v[1] for v in rows.values())
    active = sum(bool(sum(v[0][-30:])) for v in rows.values())
    start = stop - timedelta(days=364)
    selectors = ''.join(f'<option value="{escape(key)}">{escape(name)}</option>' for key, name in names.items())
    heat = ['<i aria-hidden="true"></i>'] * start.weekday()
    months = []
    for i, count in enumerate(combined):
        day = start + timedelta(days=i)
        if day.day == 1 and i < 350:
            months.append(f'<span style="left:{100*(i+start.weekday())//7/53:.2f}%">{lang.date(day, "%b")}</span>')
        level = sum(count >= t for t in [1, 5, 20, 60])
        text = counted(lang, count, "{n} commit", "{n} commits")
        heat.append(f'<span data-level="{level}" title="{day} · {escape(text)}"></span>')
    data = json.dumps(rows, separators=(",", ":")).replace("<", "\\u003c")
    monthly = sum(combined[-30:])
    interval = lang("Default branch commits · {start} – {stop} UTC",
                    start=lang.date(start, "%d %b %Y"), stop=lang.date(stop, "%d %b %Y"))
    if singular(lang, active):
        reading = lang("{n} active project out of {total} in 30 days",
                       n=lang.number(active), total=lang.number(len(projects)))
    else:
        reading = lang("{n} of {total} projects active in 30 days",
                       n=lang.number(active), total=lang.number(len(projects)))
    description = lang("Daily commits. Each column is one week, starting on Monday.")
    html = f'''<div class="heat-head"><p>{interval}</p>
    <label hidden id="scope-label">{lang("Project")} <select id="scope"><option value="all">{lang("All projects")}</option>{selectors}</select></label></div>
    <div class="facts">{fact(lang, sum(combined), "commit in 365 days", "commits in 365 days", "year")}
    {fact(lang, monthly, "commit in 30 days", "commits in 30 days", "month")}
    {fact(lang, recent, "release in 30 days", "releases in 30 days", "recent")}
    {fact(lang, sum(bool(n) for n in combined), "active day", "active days", "day")}</div>
    <div class="heat-scroll"><div class="months" aria-hidden="true">{''.join(months)}</div>
    <div class="heat" id="heat" data-start="{start}" role="img" aria-label="{escape(description)}">{''.join(heat)}</div></div>
    <div class="heat-foot"><output id="reading">{reading}</output>
    <span>{lang("Less")} <i data-level="0"></i><i data-level="1"></i><i data-level="2"></i><i data-level="3"></i><i data-level="4"></i> {lang("More")}</span></div>
    <label class="scrub" hidden>{lang("Inspect day")} <input id="day" type="range" min="0" max="364" value="364"></label>
    <script type="application/json" id="annual">{data}</script>'''
    hint = counted(lang, monthly, "{n} commit in 30 days", "{n} commits in 30 days")
    return disclosure("activity", lang("Development activity"), hint, html)


def releases(projects, names, lang=EN):
    entries = sorted((r for p in projects.values() for r in p["latest"]),
                     key=lambda r: r["date"], reverse=True)[:5]
    rows = []
    for row in entries:
        repo, tag = row["repo"], row["tag"]
        url = escape(tag_url(repo, tag))
        label = unescape(names.get(repo, repo))
        files = []
        for asset in row["assets"]:
            link = f'{github_url(repo)}/releases/download/{quote(tag, safe="")}/{quote(asset, safe="")}'
            files.append(f'<a href="{escape(link)}">{escape(asset)}</a>')
        file_count = lang("Files ({n})", n=lang.number(len(files)))
        links = (f'<details class="downloads"><summary>{file_count}</summary><div>{"".join(files)}</div></details>'
                 if files else f'<a href="{url}">{lang("Source archives ↗")}</a>')
        preview = f' <em>{lang("Pre-release")}</em>' if row["preview"] else ""
        published = lang.date(date.fromisoformat(row["date"][:10]), "%d %b %Y")
        rows.append(f'<div class="release"><time datetime="{escape(row["date"])}">{published}</time>'
                    f'<div><strong>{escape(label)}</strong> {escape(tag)}{preview}</div><a href="{url}">{lang("Release notes ↗")}</a>{links}</div>')
    hint = lang("No releases")
    if entries:
        latest = entries[0]
        name = unescape(names.get(latest["repo"], latest["repo"]))
        released = lang.date(date.fromisoformat(latest["date"][:10]), "%d %b %Y")
        hint = f'{name} {latest["tag"]} · {released}'
        if latest["preview"]:
            hint += " · " + lang("Pre-release")
    return disclosure("releases", lang("Latest releases"), hint, ''.join(rows))


def technology(projects, names, lang=EN):
    counts = Counter()
    repos = []
    for key, item in projects.items():
        counts.update(item["languages"])
        repos.extend(item.get("components", {key:item}).values())
    languages = counts.most_common(7)
    total = sum(counts.values())
    other = total - sum(n for _, n in languages)
    if other:
        languages.append((lang("Other"), other))
    colors = ["#d24322","#1e58a8","#17865b","#8157a0","#edba30","#d65491","#096575","#85857c"]
    legend, bar = [], []
    for (language, n), color in zip(languages, colors):
        name = escape(language)
        percent = lang.percent(100*n/total if total else 0)
        lines = counted(lang, n, "{n} line", "{n} lines")
        bar.append(f'<span title="{name} · {lines}" style="flex:{n};background:{color}"></span>')
        legend.append(f'<li><i style="background:{color}"></i>{name} <strong>{percent}</strong> · {lines}</li>')
    package_rows = []
    for key, item in projects.items():
        systems = platforms(item)
        if systems:
            url = escape(tag_url(key, item["stable"]))
            package_rows.append(f'<li><a href="{url}">{escape(names[key])} ↗</a><span>{" · ".join(systems)}</span></li>')
    html = f'''<div class="facts">{fact(lang, len(repos), "repository", "repositories")}
    {fact(lang, sum(r["fork"] for r in repos), "upstream fork", "upstream forks")}
    {fact(lang, sum(r["stars"] for r in repos), "star", "stars")}
    {fact(lang, sum(r["forks"] for r in repos), "fork by others", "forks by others")}</div>
    <div class="tech"><div><h3>{lang("Source by language")}</h3><div class="language-bar">{''.join(bar)}</div>
    <ul>{''.join(legend)}</ul></div><div><h3>{lang("Desktop releases")}</h3>
    <p>{lang("Platforms identified in the latest stable release assets. Open a release for architecture and installation details.")}</p>
    <ul class="systems">{''.join(package_rows)}</ul></div></div>'''
    language_count = counted(lang, len(counts), "{n} language", "{n} languages")
    repo_count = counted(lang, len(repos), "{n} repository", "{n} repositories")
    return disclosure("technology", lang("Technology stack"), f"{language_count} · {repo_count}", html)


def sections(snapshot, names, lang=EN):
    projects = snapshot["projects"]
    stop = date.fromisoformat(snapshot["updated"][:10])
    return (f'<!-- insights -->\n<section id="insights" aria-label="{escape(lang("Portfolio insights"))}">\n'
            + activity(projects, names, stop, lang) + "\n" + releases(projects, names, lang) + "\n"
            + technology(projects, names, lang) + "\n</section>\n<!-- /insights -->")
