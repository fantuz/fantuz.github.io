import json
import re
import unittest
from unittest.mock import patch

import metrics
import render
import insights
from datetime import date


class Counts(unittest.TestCase):
    def test_default_branch_history(self):
        for links, count in [("", 1), ('<a?per_page=1&page=2>; rel="next", '
                                         '<a?per_page=1&page=214>; rel="last"', 214)]:
            with patch.object(metrics, "request", return_value=([{"sha": "abc"}], links)):
                self.assertEqual(metrics.history("repo"), ("abc", count))
        with patch.object(metrics, "request", return_value=([{"sha": "abc"}], 'rel="next"')):
            with self.assertRaises(ValueError):
                metrics.history("repo")

    def test_public_releases_paginate(self):
        def release(count, draft=False):
            return dict(assets=[dict(download_count=count)], draft=draft)
        pages = [([release(3), release(40, draft=True)], 'rel="next"'), ([release(8)], "")]
        with patch.object(metrics, "request", side_effect=pages):
            self.assertEqual(metrics.release_counts("repo"), (2, 11))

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
        data = dict(sha="abc", ci=ci, commits=2, releases=0, downloads=0, lines=4)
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
        self.assertEqual(render.render(html, data, suites), html)
        self.assertEqual(html.count('<div class="stats">'), len(data["projects"]))
        self.assertEqual(html.count('<th scope="row">'), len(data["projects"]))
        self.assertEqual(re.findall(r"<b>([\d,]+)</b>", html),
                         [format(sum(d[k] for d in data["projects"].values()), ",")
                          for k in render.LABELS])
        with self.assertRaises(ValueError):
            render.render(html, {"projects": {}}, suites)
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

    def test_calendar_and_packages(self):
        data = {"activity":{"2024-02-29": 4, "2025-02-27": 7, "2025-02-28": 8},
                "stable_assets":["tool-darwin.zip","tool-linux.rpm"]}
        days = insights.history(data, date(2025,2,27))
        self.assertEqual((len(days),days[0],days[-1],sum(days)), (365,4,7,11))
        self.assertEqual(insights.platforms(data), ["macOS","Linux"])


if __name__ == "__main__":
    unittest.main()
