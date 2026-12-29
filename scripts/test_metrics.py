import json
import re
import unittest
import struct
from xml.etree import ElementTree
from unittest.mock import patch

import metrics
import render
import seo
import insights
import traffic
from languages import LANGUAGES
from datetime import date


class Counts(unittest.TestCase):
    def test_portfolio_languages(self):
        site = metrics.ROOT / "_site"
        source = (site / "index.html").read_text("utf-8")
        data = json.loads((metrics.ROOT / "_metrics.json").read_text("utf-8"))
        headings = {
            "en": ("Software &amp; Systems Engineer", "Development activity", "No traffic report"),
            "fr": ("Ingénieur logiciel et systèmes", "Activité de développement", "Aucun rapport de trafic"),
            "it": ("Ingegnere del software e dei sistemi", "Attività di sviluppo", "Nessun rapporto sul traffico"),
        }
        for lang in LANGUAGES:
            with self.subTest(locale=lang.code):
                page = (site / lang.page).read_text("utf-8")
                self.assertIn(f'<html lang="{lang.code}">', page)
                nav = page.split('<nav class="locales"', 1)[1].split("</nav>", 1)[0]
                self.assertEqual(nav.count('aria-current="page"'), 1)
                self.assertRegex(nav, f'<a lang="{lang.code}"[^>]+aria-current="page"')
                for code in ("en", "fr", "it"):
                    self.assertIn(f'hreflang="{code}"', nav)
                self.assertEqual(page.count(f'href="./{lang.cv}"'), 2)
                self.assertEqual((site / lang.cv).read_bytes(), (metrics.ROOT / lang.cv).read_bytes())
                self.assertNotRegex(page.lower(), r"mailto:|tel:|file:///|noindex|data:application/pdf")
                self.assertEqual(metrics.CARD.findall(page), metrics.CARD.findall(source))
                self.assertEqual(page.count('class="result"'), 12)
                self.assertEqual(page.count('<span data-level="'), 365)
                self.assertEqual(re.search(r'id="annual">(.+?)</script>', page)[1],
                                 re.search(r'id="annual">(.+?)</script>', source)[1])
                for key in render.LABELS:
                    total = sum(item[key] for item in data["projects"].values())
                    self.assertIn(f'<b>{lang.number(total)}</b>', page)
                title, activity, missing = headings[lang.code]
                self.assertIn(title, page)
                self.assertIn(activity, page)
                self.assertIn(missing, render.traffic_panel({"repo": {}}, {}, lang=lang))

    def test_portfolio_seo(self):
        site = metrics.ROOT / "_site"
        verification = "googlec1debb472ff377e9.html"
        expected = b"google-site-verification: googlec1debb472ff377e9.html"
        self.assertEqual((metrics.ROOT / verification).read_bytes(), expected)
        self.assertEqual((site / verification).read_bytes(), expected)
        social = (site / "social-card.png").read_bytes()
        self.assertEqual(social[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", social[16:24]), (1200, 630))
        self.assertIn("Sitemap: " + seo.ROOT_URL + "sitemap.xml",
                      (site / "robots.txt").read_text("utf-8"))
        sitemap = ElementTree.parse(site / "sitemap.xml")
        locs = [node.text for node in sitemap.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        self.assertEqual(len(locs), len(set(locs)))
        self.assertTrue(all(url.startswith(seo.ROOT_URL) for url in locs))
        for lang in LANGUAGES:
            with self.subTest(locale=lang.code):
                page = (site / lang.page).read_text("utf-8")
                head = page.split("</head>", 1)[0]
                canonical = seo.ROOT_URL + ("" if lang.code == "en" else lang.page)
                self.assertIn(canonical, locs)
                self.assertEqual(head.count('<meta property="og:title"'), 1)
                self.assertEqual(head.count('<meta name="twitter:card"'), 1)
                self.assertIn(f'<meta property="og:url" content="{canonical}">', head)
                self.assertIn(f'<meta property="og:image" content="{seo.CARD_URL}">', head)
                metadata = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', head)[1])
                self.assertEqual(metadata["url"], canonical)
                self.assertEqual(metadata["inLanguage"], lang.code)
                self.assertEqual(metadata["mainEntity"]["@type"], "Person")
                for code in ("en", "fr", "it", "x-default"):
                    self.assertEqual(head.count(f'hreflang="{code}"'), 1)

    def test_repository_owners(self):
        self.assertEqual(metrics.github_path("OpenThereminV4/commits"), "fantuz/OpenThereminV4/commits")
        for key in ("OpenTheremin_V4_with_MIDI", "SDR-revival"):
            self.assertEqual(metrics.github_path(key + "/actions/runs"),
                             f"fantuznet/{key}/actions/runs")
            with patch.object(metrics, "request", return_value=(
                    {"private": False, "full_name": "fantuz/" + key}, "")):
                with self.assertRaises(ValueError):
                    metrics.measure(key, None, {})
            record = dict(repo=key, date="2026-01-01T00:00:00Z", tag="v1/rc",
                          assets=["a file.zip"], preview=True)
            html = insights.releases({key: {"latest": [record]}}, {})
            base = f"https://github.com/fantuznet/{key}/releases/"
            self.assertIn(base + "tag/v1%2Frc", html)
            self.assertIn(base + "download/v1%2Frc/a%20file.zip", html)

    def test_gallery_navigation(self):
        site = metrics.ROOT / "_site"
        html = (site / "index.html").read_text("utf-8")
        self.assertIn('href="https://fantuznet.github.io/OpenTheremin_V4_with_MIDI/"', html)
        self.assertIn('data-project="SDR-revival"><a href="https://fantuznet.github.io/SDR-revival/"', html)
        self.assertEqual(html.split("</header>", 1)[0].count(
            'href="https://github.com/fantuz" rel="me" aria-label="Follow me on GitHub"'), 1)
        for key in metrics.FANTUZNET:
            self.assertIn(key, metrics.CARD.findall(html))
            self.assertIn(f'href="https://github.com/fantuznet/{key}"', html)
            self.assertNotIn("github.com/fantuz/" + key, html)
        topics = [row.split("|") for row in re.findall(r'<article data-topics="([^"]+)"', html)]
        badges = re.findall(r'data-filter="([^"]+)">[^<]+<span>(\d+)</span>', html)
        expected = {key: sum(key in row for row in topics) for row in topics for key in row}
        self.assertEqual({key: int(n) for key, n in badges}, {"All": len(topics), **expected})

    def test_project_destinations(self):
        for lang in LANGUAGES:
            page = (metrics.ROOT / "_site" / lang.page).read_text("utf-8")
            cards = re.findall(r'<article[^>]*data-project="([^"]+)">(.+?)</article>', page, re.S)
            names = [key for key, _ in cards]
            self.assertEqual(names, metrics.CARD.findall(page))
            self.assertEqual(len(set(names)), len(names))
            self.assertIn("arduino-boat", names)
            for key, card in cards:
                with self.subTest(locale=lang.code, project=key):
                    source = metrics.github_url(key)
                    if key == "adamaudio-controller":
                        destination = source  # No Pages deployment yet.
                    elif key in metrics.FANTUZNET:
                        destination = f"https://fantuznet.github.io/{key}/"
                    else:
                        destination = f"./{key}/"
                    self.assertTrue(card.lstrip().startswith(f'<a href="{destination}">'))
                    self.assertEqual(re.findall(r'<a class="star" href="([^"]+)"', card), [source])

    def test_audio_wind_and_translations(self):
        root = metrics.ROOT
        projects = json.loads((root / "_metrics.json").read_text("utf-8"))["projects"]
        repos = traffic.repositories(projects)
        for lang, heading, read in zip(
            LANGUAGES, ("Technical translations", "Traductions techniques", "Traduzioni tecniche"),
            ("Read in Italian", "Lire en italien", "Leggi in italiano"),
        ):
            with self.subTest(locale=lang.code):
                page = (root / "_site" / lang.page).read_text("utf-8")
                cards = metrics.CARD.findall(page)
                self.assertEqual(page.count('id="translations"'), 1)
                books = page.split('id="translations"', 1)[1].split("</section>", 1)[0]
                self.assertIn(heading, books)
                self.assertEqual(books.count(f">{read}</a>"), 2)
                for version, path in ((2, "readme"), (3, "it")):
                    self.assertIn(f'https://http{version}-explained.haxx.se/{path}"', books)
                    self.assertIn(f"github.com/bagder/http{version}-explained/tree/master/it", books)
                    self.assertNotIn(f"http{version}-explained", repos)
                for name in ("adamaudio-controller", "arduino-boat"):
                    self.assertEqual(cards.count(name), 1)
                    self.assertEqual(repos.count(name), 1)
                    self.assertIn(f'<option value="{name}">', page)
                for selection, count in re.findall(r'data-show="([^"]+)"[^>]*>.*?class="number">(\d+)', page):
                    self.assertEqual(len(selection.split()), int(count))
        sample = {"activity": {}, "stable": None}
        self.assertIn("/tree/v0.2.0", insights.resources("arduino-boat", sample, date.today()))
        sample["stable"] = "v1.0"
        self.assertIn("/releases/tag/v1.0", insights.resources("arduino-boat", sample, date.today()))

    def test_star_links(self):
        html = (metrics.ROOT / "_site/index.html").read_text("utf-8")
        for card in re.findall(r"<article\b.*?</article>", html, re.S):
            repo = metrics.CARD.match(card)[1]
            name = re.search(r"<h3>([^<]+)", card)[1]
            with self.subTest(repo=repo):
                self.assertEqual(card.count('class="star"'), 1)
                self.assertIn('</p><div class="stats"><a class="star" '
                              f'href="{metrics.github_url(repo)}" aria-label="Star {name} on GitHub"', card)

    def test_professional_homepage(self):
        root = metrics.ROOT
        site = root / "_site"
        html = (site / "index.html").read_text("utf-8")
        selected = html.split('id="selected"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(re.findall(r'aria-label="Open ([^"]+)"', selected),
                         ["DNSProxy", "NSLU2 Revival", "Entropy Service"])
        self.assertEqual(html.count('class="result"'), 12)
        cards = set(metrics.CARD.findall(html))
        self.assertEqual(set(re.findall(r'data-project="([^"]+)"', html)), cards)
        topics = [set(value.split()) for value in re.findall(r'data-show="([^"]+)"', html)]
        self.assertEqual(set.union(*topics[:-1]), cards)
        self.assertEqual(topics[-1], cards)
        cv = "Massimiliano-Fantuzzi-CV.pdf"
        self.assertEqual(html.count(f'href="./{cv}"'), 2)
        self.assertEqual((root / cv).read_bytes(), (site / cv).read_bytes())
        self.assertNotRegex(html.lower(), r"mailto:|tel:|file:///|noindex|data:application/pdf")

    def test_sdr_address_redirects(self):
        page = (metrics.ROOT / "_site/SDR-revival/index.html").read_text("utf-8")
        base = "https://fantuznet.github.io/SDR-revival/"
        # With JavaScript, without it, by hand, and for search engines.
        self.assertIn(f"location.replace('{base}'", page)
        self.assertIn(f'<noscript><meta http-equiv="refresh" content="0; url={base}index.html">', page)
        self.assertIn(f'<a href="{base}index.html">', page)
        self.assertIn(f'<link rel="canonical" href="{base}">', page)
        # The chapters of the former guide keep their links.
        self.assertEqual(dict(re.findall(r"'#demo-(\w+)': '([^']+)'", page)), {
            "signals": "signals.html",
            "adsb": "adsb.html",
            "tdoa": "tdoa.html",
            "dashboard": "dashboard/",
            "inventions": "inventions.html",
        })

    def test_default_branch_history(self):
        stamp = "2026-01-02T03:04:05Z"
        result = [{"sha":"abc", "commit":{"committer":{"date":stamp}}}]
        for links, count in [("", 1), ('<a?per_page=1&page=2>; rel="next", '
                                         '<a?per_page=1&page=214>; rel="last"', 214)]:
            with patch.object(metrics, "request", return_value=(result, links)):
                self.assertEqual(metrics.history("repo"), ("abc", count, stamp))
        with patch.object(metrics, "request", return_value=([{"sha": "abc"}], 'rel="next"')):
            with self.assertRaises(ValueError):
                metrics.history("repo")

    def test_public_releases_paginate(self):
        def release(count, draft=False):
            return dict(assets=[dict(download_count=count)], draft=draft)
        pages = [([release(3), release(40, draft=True)], 'rel="next"'), ([release(8)], "")]
        with patch.object(metrics, "request", side_effect=pages):
            self.assertEqual(metrics.release_counts("repo"), (2, 11))

    def test_release_files_are_not_download_counts(self):
        release = dict(draft=False, tag_name="v1", prerelease=False,
                       published_at="2026-01-01T00:00:00Z",
                       assets=[dict(name="bundle.zip", download_count=12)])
        records = []
        with patch.object(metrics, "pages", return_value=[release]):
            self.assertEqual(metrics.release_counts("repo", records), (1, 12))
            release["assets"][0]["download_count"] += 5
            self.assertEqual(metrics.release_counts("repo"), (1, 17))
        for lang, title in zip(LANGUAGES, ("Files (1)", "Fichiers (1)", "File (1)")):
            html = insights.releases({"repo": {"latest": records}}, {}, lang)
            self.assertIn(f"<summary>{title}</summary>", html)

    def test_activity_summaries_in_all_languages(self):
        data = json.loads((metrics.ROOT / "_metrics.json").read_text("utf-8"))
        stamp, slug, revision = max(render.tip(k, v) for k, v in data["projects"].items())
        for lang in LANGUAGES:
            page = (metrics.ROOT / "_site" / lang.page).read_text("utf-8")
            section = page.split('id="statistics"', 1)[1].split("<!-- /insights -->", 1)[0]
            self.assertIn(f'href="{metrics.github_url(slug)}/commit/{revision}"', section)
            self.assertIn(f'<time id="last-commit" datetime="{stamp}">', section)
            groups = re.findall(r'<details [^>]*class="[^"]*counters"><summary>(.*?)</summary>',
                                section.replace("\n", ""))
            self.assertEqual(len(groups), 2)
            for summary, title in zip(groups, ("Code and releases", "GitHub traffic")):
                self.assertIn(lang(title), summary)
                self.assertEqual(summary.count('class="metric"'), 4)
            self.assertIn(lang("14 days per repo"), groups[1])
            for anchor in ("activity", "releases", "technology"):
                self.assertIn(f'<details class="insight" id="{anchor}">', section)

    def test_release_summary_uses_latest_publication(self):
        old = dict(repo="repo", tag="v1", date="2026-01-01", preview=False, assets=[])
        new = dict(old, tag="v2<rc>", date="2026-02-02", preview=True)
        for lang in LANGUAGES:
            page = insights.releases({"repo": {"latest": [old, new]}}, {"repo": "A &amp; B"}, lang)
            summary = page.split("<small>", 1)[1].split("</small>", 1)[0]
            self.assertIn("A &amp; B v2&lt;rc&gt;", summary)
            self.assertIn(lang.date(date(2026, 2, 2), "%d %b %Y"), summary)
            self.assertIn(lang("Pre-release"), summary)
            self.assertNotIn("v1", summary)
            self.assertIn(lang("No releases"), insights.releases({}, {}, lang))

    def test_source_scope(self):
        for name in ["librarian/studio.html", "tests/app.cjs", "lib/functions/init.sh", "x.go"]:
            self.assertTrue(metrics.source_file("KORG-VOLCA-revival", name))
        for name in ["studio.html", "docs/index.html", "x/vendor/file.rs", "static/app.min.js",
                     "node_modules/x/index.js", "recovery/index.html", "Cargo.lock", "README.md"]:
            self.assertFalse(metrics.source_file("KORG-VOLCA-revival", name))

    def test_ci_scope(self):
        def run(num, result, event="push"):
            return dict(id=num, event=event, path=".github/workflows/check.yml",
                        head_sha="abc", workflow_id=num, conclusion=result)
        runs = [run(1, "success"), run(2, "failure"), run(3, "success", "pull_request")]
        jobs = [dict(id=1, conclusion="success", steps=[
            dict(name="Install pytest", conclusion="success"),
            dict(name="Test on Windows", conclusion="skipped"),
            dict(name="Run tests", conclusion="success")])]
        with patch.object(metrics, "request", return_value=({"workflow_runs": runs}, "")), \
                patch.object(metrics, "pages", side_effect=[jobs, []]):
            ci = metrics.ci("repo", "main", "abc")
        self.assertEqual((ci["state"], ci["evidence"], ci["steps"], ci["jobs"]),
                         ("failed", 2, 1, 1))
        data = dict(sha="abc", committed="2026-01-01T00:00:00Z", ci=ci, commits=2, releases=0, downloads=0, lines=4)
        suite = {"repo": dict(sha="abc", run=1, job=1, passed=5, kind="Rust", suite="Linux")}
        self.assertIn("5 Rust tests", render.project("repo", data, "Demo", suite)[0])
        ci["successful_jobs"] = [4]
        self.assertIn("1 test step", render.project("repo", data, "Demo", suite)[0])
        data["sha"] = "def"
        self.assertIn("Last CI failed", render.project("repo", data, "Demo", suite)[0])
        with patch.object(metrics, "request", return_value=({"workflow_runs": []}, "")):
            self.assertEqual(metrics.ci("repo", "main", "abc")["state"], "none")

    def test_standalone_page(self):
        root = metrics.ROOT
        data = json.loads((root / "_metrics.json").read_text("utf-8"))
        suites = json.loads((root / "scripts/suites.json").read_text("utf-8"))
        html = (root / "_site/index.html").read_text("utf-8")
        reports = json.loads((root / "_traffic.json").read_text("utf-8"))
        self.assertEqual(render.render(html, data, suites, reports), html)
        summary, traffic_html = html.split('<details id="traffic"', 1)
        self.assertEqual(traffic_html.split("</details>", 1)[0].count('<th scope="row">'),
                         len(traffic.repositories(data["projects"])))
        self.assertEqual(summary.count('/commit/'), len(data["projects"]) + 1)
        self.assertEqual(html.count('<div class="stats">'), len(data["projects"]))
        self.assertEqual(summary.count('<th scope="row">'), len(data["projects"]))
        self.assertEqual(re.findall(r"<b>([\d,]+)</b>", html),
                         [format(sum(d[k] for d in data["projects"].values()), ",")
                          for k in render.LABELS])
        with self.assertRaises(ValueError):
            render.render(html, {"projects": {}}, suites, reports)
        self.assertEqual(html.count('<div class="release">'), 5)
        self.assertEqual(html.count('<div class="extras">'), len(data["projects"]))
        self.assertEqual(html.count('<span data-level="'), 365)
        for entry in data["projects"].values():
            self.assertEqual(sum(entry["languages"].values()), entry["lines"])
            self.assertLessEqual(sum(entry["activity"].values()), entry["commits"])
        group = data["projects"]["hsync"]
        self.assertEqual(len(group["components"]), 5)
        for field in ("commits", "lines", "releases", "downloads"):
            self.assertEqual(group[field], sum(x[field] for x in group["components"].values()))

    def test_latest_commit_in_group(self):
        group = {"components": {
            "hsync": {"committed":"2025-01-01T00:00:00Z","sha":"abc"},
            "hsync-client": {"committed":"2026-01-02T12:00:00Z","sha":"def"}}}
        link = render.commit_link(render.tip("hsync", group))
        self.assertIn("github.com/fantuz/hsync-client/commit/def", link)
        self.assertIn("02 Jan 2026 · 12:00 UTC", link)

    def test_traffic_reports(self):
        payload = {"count": 4, "uniques": 2, "views": [
            {"timestamp": f"2026-01-0{i}T00:00:00Z", "count": 2, "uniques": 2}
            for i in (2, 1)]}
        item = traffic.totals(payload, "views")
        self.assertEqual(item, {"count":4,"unique":2,"last":"2026-01-02"})
        zero = traffic.totals({"count":0, "uniques":0, "clones":[]}, "clones")
        projects = {"hsync":{"components":{"hsync":{}, "hsync-client":{}}}, "other":{}}
        report = {"captured":"2026-01-04T00:00Z","views":item,"clones":zero}
        reports = {"hsync":report,"hsync-client":report,"unlisted":report}
        html = render.traffic_panel(projects, reports)
        self.assertEqual(re.findall(r"<strong>([0-9]+)</strong>",html), ["0","0","8","4"])
        self.assertIn("2 of 3 repositories",html)
        self.assertIn("No traffic report",html)
        self.assertIn("Unavailable",render.traffic_panel(projects,{}))
        with self.assertRaises(ValueError):
            traffic.totals(dict(payload, uniques=99),"views")

    def test_traffic_fallback_and_owner_isolation(self):
        previous = {"SDR-revival":{"captured":"2026-01-01T00:00Z"}}
        projects = {"SDR-revival":{},"hsync":{}}
        with patch.object(traffic, "request", side_effect=TimeoutError()) as request, patch("builtins.print"):
            result = traffic.collect(projects,previous,{"fantuznet":"org"})
            request.assert_called_once_with("SDR-revival",token="org")
        self.assertEqual(result,dict(previous,hsync=None))
        with patch.object(traffic, "request", return_value=({"private":True}, "")):
            with self.assertRaises(ValueError):
                traffic.read("SDR-revival","org")

    def test_traffic_backup_selects_newest_valid_aggregates(self):
        projects = {"hsync": {"components": {"hsync": {}, "hsync-client": {}}}, "other": {}}
        values = dict(count=5, unique=3, last="2024-01-01")
        old = dict(captured="2024-01-02T11:45Z", views=values, clones=values)
        new = dict(old, captured="2024-01-03T13:01Z", views=dict(values, count=0, unique=0, extra=7))
        published = {"other": dict(new, unknown="discard"), "outside": old,
                     "hsync": dict(new, clones=dict(values, unique=6)),
                     "hsync-client": dict(new, captured="2999-01-01T00:00Z")}
        local = {"other": old, "hsync": old}
        result = traffic.public_reports(projects, local, published)
        self.assertEqual(set(result), {"other", "hsync", "hsync-client"})
        self.assertEqual(result["hsync"], old)
        self.assertIsNone(result["hsync-client"])
        self.assertEqual(result["other"]["views"], dict(values, count=0, unique=0))
        self.assertEqual(set(result["other"]), {"captured", "views", "clones"})
        self.assertEqual(traffic.public_reports(projects, result, local), result)
        with patch.object(traffic, "urlopen", side_effect=TimeoutError), patch("builtins.print"):
            self.assertEqual(traffic.last_deployment(), {})

    def test_saved_traffic_is_dated_and_counts_can_decrease(self):
        projects = {"entropy-service": {}, "SDR-revival": {}}
        values = dict(count=7, unique=3, last=None)
        old = dict(captured="2024-01-02T11:45Z", views=values, clones=values)
        new = dict(old, captured="2024-01-04T11:00Z", clones=dict(values, count=4))
        with patch.object(traffic, "read", return_value=new) as read, patch("builtins.print"):
            reports = traffic.collect(projects, {name: old for name in projects}, {"fantuz": "personal"})
            read.assert_called_once_with("entropy-service", "personal")
        self.assertEqual(reports, {"entropy-service": new, "SDR-revival": old})
        for lang in LANGUAGES:
            html = render.traffic_panel(projects, reports, lang, measured="2024-01-04T10:59Z")
            self.assertIn(lang("Partly saved"), html)
            self.assertIn("<strong>11</strong>", html)
            self.assertIn("11:45 UTC", html)
            self.assertIn("11:00 UTC", html)
            fallback = render.traffic_panel(projects, reports, lang, measured="2024-01-05T09:30Z")
            self.assertIn(lang("Saved report"), fallback)
            fresh = render.traffic_panel(projects, {k: new for k in projects}, lang, measured=new["captured"])
            self.assertNotIn('class="saved-note"', fresh)

    def test_public_traffic_snapshot_matches_site(self):
        root = metrics.ROOT
        reports = json.loads((root / "_traffic.json").read_text("utf-8"))
        published = json.loads((root / "_site/traffic.json").read_text("utf-8"))
        self.assertEqual(published, reports)
        for lang in LANGUAGES:
            html = (root / "_site" / lang.page).read_text("utf-8")
            self.assertIn(" UTC</span></time>", html)
            if any(reports.values()):
                for _, source, key, _ in render.TRAFFIC:
                    total = sum(report[source][key] for report in reports.values() if report)
                    self.assertIn(f"<strong>{lang.number(total)}</strong>", html)

    def test_calendar_and_packages(self):
        data = {"activity":{"2024-02-29": 4, "2025-02-27": 7, "2025-02-28": 8},
                "stable_assets":["tool-darwin.zip","tool-linux.rpm"]}
        days = insights.history(data, date(2025,2,27))
        self.assertEqual((len(days),days[0],days[-1],sum(days)), (365,4,7,11))
        self.assertEqual(insights.platforms(data), ["macOS","Linux"])


if __name__ == "__main__":
    unittest.main()
