"""Offline tests for scripts/refresh.py. Run: python3 -m unittest discover -s tests -v"""

from __future__ import annotations

import copy
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import refresh as gen  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "sample.json"
DATA = json.loads(FIXTURE.read_text(encoding="utf-8"))
CFG = gen.load_config(ROOT / "profile.toml")
UTC = dt.timezone.utc
SEATTLE = CFG.tz


def days(*counts: int, start: dt.date = dt.date(2026, 1, 1)) -> list[tuple[dt.date, int]]:
    return [(start + dt.timedelta(days=i), c) for i, c in enumerate(counts)]


class StreakTests(unittest.TestCase):
    def test_current_and_longest(self):
        self.assertEqual(gen.streaks(days(1, 1, 1, 0, 1, 1)), (2, 3))

    def test_today_without_contributions_keeps_the_streak(self):
        self.assertEqual(gen.streaks(days(0, 2, 3, 0)), (2, 2))

    def test_yesterday_without_contributions_ends_it(self):
        self.assertEqual(gen.streaks(days(4, 0, 0)), (0, 1))

    def test_empty(self):
        self.assertEqual(gen.streaks([]), (0, 0))


def repo(name, langs, archived=False, stars=0):
    return {"name": name, "isArchived": archived, "stargazerCount": stars,
            "languages": {"edges": [{"size": s, "node": {"name": n, "color": "#123456"}}
                                    for n, s in langs]}}


class LanguageTests(unittest.TestCase):
    def cfg(self, **kw):
        c = copy.deepcopy(CFG)
        for k, v in kw.items():
            setattr(c, k, v)
        return c

    def test_shares_sum_to_one_with_other_bucket(self):
        repos = [repo("a", [("HCL", 60), ("Go", 20)]), repo("b", [("Shell", 10), ("Python", 10)])]
        langs = gen.summarize_languages(repos, self.cfg(languages_to_show=2))
        self.assertEqual([l.name for l in langs], ["HCL", "Go", "Other"])
        self.assertAlmostEqual(sum(l.share for l in langs), 1.0)
        self.assertAlmostEqual(langs[-1].share, 0.2)

    def test_exclusions_and_archived(self):
        repos = [repo("keep", [("HCL", 10), ("Makefile", 90)]),
                 repo("skip-me", [("Java", 1000)]),
                 repo("old", [("Perl", 1000)], archived=True)]
        langs = gen.summarize_languages(repos, self.cfg(
            exclude_languages=["makefile"], exclude_repos=["Skip-Me"], include_archived=False))
        self.assertEqual([(l.name, l.share) for l in langs], [("HCL", 1.0)])

    def test_no_languages(self):
        self.assertEqual(gen.summarize_languages([repo("a", [])], CFG), [])


class FeaturedTests(unittest.TestCase):
    def setUp(self):
        self.featured = gen.summarize_featured(DATA["featured"], CFG)

    def test_reads_title_status_and_roadmap(self):
        f = self.featured
        self.assertEqual(f.title, "Ginkgo Leaf")
        self.assertTrue(f.status.startswith("GitHub setup"))
        self.assertEqual(len(f.roadmap), 5)
        self.assertEqual(f.roadmap[0].title, "December: foundations")
        self.assertIn("Terraform state", f.roadmap[0].detail)
        self.assertEqual(f.roadmap[-1].title, "April: launch")

    def test_checked_items_count_as_done(self):
        md = "## Roadmap\n\n- [x] **One.** a\n- [ ] **Two.** b\n- [X] Three\n\n## Next\n- [ ] not me\n"
        self.assertEqual([(m.done, m.title) for m in gen.parse_roadmap(md)],
                         [(True, "One"), (False, "Two"), (True, "Three")])

    def test_adrs_newest_first_with_metadata(self):
        d = self.featured.decisions
        self.assertEqual([x.number for x in d], ["0004", "0003", "0002"])
        self.assertEqual(d[1].title, "Application stack")
        self.assertEqual((d[1].status, d[1].date), ("Accepted", "2026-11-24"))
        self.assertTrue(d[0].url.endswith("/blob/main/docs/adr/0004-rename-to-ginkgo-leaf.md"))

    def test_merged_prs_newest_first(self):
        self.assertEqual([p.number for p in self.featured.merged], [13, 12, 11])

    def test_markdown(self):
        md = gen.render_featured_md(self.featured, SEATTLE)
        self.assertIn("### Now building: [Ginkgo Leaf](https://github.com/matt-wiese/ginkgo-leaf)", md)
        self.assertIn("actions/workflows/ci.yml/badge.svg", md)
        self.assertIn("**Roadmap** · 0 of 5 milestones done", md)
        self.assertIn("- [ ] **December: foundations.**", md)
        # Merged at 04:14 UTC on Dec 3 is the evening of Dec 2 in Seattle.
        self.assertIn("merged Dec 2, 2026", md)

    def test_untrusted_titles_cannot_break_out(self):
        raw = copy.deepcopy(DATA["featured"])
        raw["pullRequests"]["nodes"][0]["title"] = "evil --> <!-- END:featured --> [x](y) | z"
        md = gen.render_featured_md(gen.summarize_featured(raw, CFG), UTC)
        self.assertNotIn("-->", md.replace("--&gt;", ""))
        self.assertNotIn("<!--", md)
        self.assertIn(r"\[x\]", md)

    def test_missing_pieces_are_skipped(self):
        raw = {"name": "x", "url": "https://github.com/o/x", "readme": None, "adrs": None,
               "pullRequests": {"nodes": []}}
        cfg = copy.deepcopy(CFG)
        cfg.ci_workflow = ""
        md = gen.render_featured_md(gen.summarize_featured(raw, cfg), UTC)
        self.assertEqual(md, "### Now building: [x](https://github.com/o/x)\n")



class ReadmeSectionTests(unittest.TestCase):
    TEXT = "intro\n<!-- BEGIN:featured -->\nold\n<!-- END:featured -->\noutro\n"

    def test_replaces_only_between_markers(self):
        out = gen.replace_section(self.TEXT, "featured", "new body")
        self.assertTrue(out.startswith("intro\n<!-- BEGIN:featured -->"))
        self.assertTrue(out.endswith("<!-- END:featured -->\noutro\n"))
        self.assertIn("\n\nnew body\n\n", out)
        self.assertNotIn("old", out)

    def test_idempotent(self):
        once = gen.replace_section(self.TEXT, "featured", "x")
        self.assertEqual(gen.replace_section(once, "featured", "x"), once)

    def test_missing_or_doubled_markers_are_errors(self):
        for bad in ("no markers", self.TEXT + self.TEXT,
                    "<!-- END:featured -->\n<!-- BEGIN:featured -->"):
            with self.assertRaises(ValueError):
                gen.replace_section(bad, "featured", "x")

    def test_committed_readme_has_markers(self):
        gen.replace_section((ROOT / "README.md").read_text(encoding="utf-8"), "featured", "")


class SvgTests(unittest.TestCase):
    def assert_svg(self, text: str):
        root = ET.fromstring(text)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertIn("viewBox", root.attrib)

    def test_stats_card_both_themes(self):
        activity = gen.summarize_activity(DATA["user"], CFG)
        self.assertEqual(activity.stars, 5)
        self.assertGreater(len(activity.weeks), 50)
        for theme in gen.THEMES:
            svg = gen.render_stats_svg(activity, theme)
            self.assert_svg(svg)
            self.assertIn(f"{activity.total:,}", svg)
            self.assertEqual(svg, gen.render_stats_svg(activity, theme), "not deterministic")

    def test_stats_card_with_nothing_to_show(self):
        empty = gen.Activity(as_of=dt.date(2026, 1, 1), total=0, commits=0, pull_requests=0,
                             reviews=0, issues=0, private=0, stars=0, current_streak=0,
                             longest_streak=0, weeks=[], languages=[])
        for theme in gen.THEMES:
            svg = gen.render_stats_svg(empty, theme)
            self.assert_svg(svg)
            self.assertIn("No language data yet", svg)
            self.assertIn("No current streak", svg)

    def test_banner_embeds_the_leaf_once_and_places_three_copies(self):
        self.assertIsNotNone(CFG.leaf)
        for theme in gen.THEMES:
            svg = gen.render_banner_svg(CFG, theme)
            self.assert_svg(svg)
            self.assertEqual(svg.count("data:image/png;base64,"), 1)
            self.assertEqual(svg.count('<use href="#leaf"'), 3)
            self.assertNotIn("file:", svg)

    def test_banner_without_an_image(self):
        cfg = copy.deepcopy(CFG)
        cfg.leaf = None
        svg = gen.render_banner_svg(cfg, "dark")
        self.assert_svg(svg)
        self.assertNotIn("<use", svg)

    def test_png_size(self):
        data = (ROOT / "assets" / "ginkgo-leaf.png").read_bytes()
        width, height = gen.png_size(data)
        self.assertGreater(width, 0)
        self.assertGreater(height, 0)
        with self.assertRaises(ValueError):
            gen.png_size(b"GIF89a" + bytes(40))

    def test_banner_escapes_text(self):
        cfg = copy.deepcopy(CFG)
        cfg.name, cfg.tagline, cfg.chips = "A & <B>", ["x < y"], ["c&d"]
        for theme in gen.THEMES:
            self.assert_svg(gen.render_banner_svg(cfg, theme))


class GraphQLTests(unittest.TestCase):
    @staticmethod
    def ok(data):
        return io.BytesIO(json.dumps({"data": data}).encode())

    @staticmethod
    def http_error(code, body=b"{}"):
        return urllib.error.HTTPError(gen.GRAPHQL_URL, code, "err", {}, io.BytesIO(body))

    def run_with(self, responses, **kw):
        calls, sleeps = [], []

        def opener(req, timeout):
            calls.append(req)
            r = responses.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        with redirect_stderr(io.StringIO()):
            result = gen.graphql("q", {}, "t", opener=opener, sleep=sleeps.append, **kw)
        return result, calls, sleeps

    def test_retries_server_errors_then_succeeds(self):
        result, calls, sleeps = self.run_with(
            [self.http_error(502), urllib.error.URLError("reset"), self.ok({"a": 1})])
        self.assertEqual(result, {"a": 1})
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [2, 4])
        self.assertEqual(calls[0].get_header("Authorization"), "bearer t")

    def test_bad_token_fails_fast(self):
        with self.assertRaises(gen.GitHubError):
            self.run_with([self.http_error(401)])

    def test_rate_limit_is_retried(self):
        result, calls, _ = self.run_with(
            [self.http_error(403, b'{"message":"API rate limit exceeded"}'), self.ok({})])
        self.assertEqual(len(calls), 2)

    def test_not_found_is_not_retried(self):
        body = io.BytesIO(json.dumps({"errors": [{"type": "NOT_FOUND", "message": "no"}]}).encode())
        with self.assertRaises(gen.GitHubError):
            self.run_with([body])

    def test_gives_up(self):
        with self.assertRaises(gen.GitHubError), redirect_stderr(io.StringIO()):
            self.run_with([self.http_error(503)] * 2, attempts=2)

    def test_pagination(self):
        page1 = copy.deepcopy(DATA["user"])
        page1["repositories"] = {"pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                                 "nodes": DATA["user"]["repositories"]["nodes"][:3]}
        page2 = copy.deepcopy(DATA["user"])
        page2["repositories"] = {"pageInfo": {"hasNextPage": False, "endCursor": None},
                                 "nodes": DATA["user"]["repositories"]["nodes"][3:]}
        bodies = [self.ok({"user": page1}), self.ok({"user": page2})]
        seen = []

        def opener(req, timeout):
            seen.append(json.loads(req.data)["variables"]["cursor"])
            return bodies.pop(0)

        user = gen.fetch_user(CFG, "t", dt.datetime(2026, 12, 3, tzinfo=UTC), opener=opener)
        self.assertEqual(seen, [None, "c1"])
        self.assertEqual(len(user["repositories"]["nodes"]), 7)


class EndToEndTests(unittest.TestCase):
    def test_fixture_run_is_idempotent_and_only_touches_the_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            readme = tmp / "README.md"
            original = (ROOT / "README.md").read_text(encoding="utf-8")
            readme.write_text(original, encoding="utf-8")
            argv = ["--fixture", str(FIXTURE), "--readme", str(readme),
                    "--out", str(tmp / "build"), "--assets", str(tmp / "assets")]
            with redirect_stderr(io.StringIO()):
                self.assertEqual(gen.main(argv), 0)
            first = {p.name: p.read_bytes() for p in tmp.rglob("*") if p.is_file()}
            self.assertEqual(set(first), {"README.md", "stats-dark.svg", "stats-light.svg",
                                          "header-dark.svg", "header-light.svg"})
            updated = readme.read_text(encoding="utf-8")
            begin, end = "<!-- BEGIN:featured -->", "<!-- END:featured -->"
            self.assertEqual(updated.split(begin)[0], original.split(begin)[0])
            self.assertEqual(updated.split(end)[1], original.split(end)[1])
            self.assertIn("Now building", updated)

            with redirect_stderr(io.StringIO()):
                self.assertEqual(gen.main(argv), 0)
            second = {p.name: p.read_bytes() for p in tmp.rglob("*") if p.is_file()}
            self.assertEqual(first, second)

    def test_committed_banner_is_up_to_date(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(gen.main(["--check"]), 0,
                             "Run `python3 scripts/refresh.py --offline` and commit assets/")

    def test_one_failing_part_keeps_the_others(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            broken = copy.deepcopy(DATA)
            del broken["user"]["contributionsCollection"]
            fixture = tmp / "broken.json"
            fixture.write_text(json.dumps(broken), encoding="utf-8")
            readme = tmp / "README.md"
            readme.write_text((ROOT / "README.md").read_text(encoding="utf-8"), encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                code = gen.main(["--fixture", str(fixture), "--readme", str(readme),
                                 "--out", str(tmp / "build"), "--assets", str(tmp / "assets")])
            self.assertEqual(code, 1)
            self.assertFalse((tmp / "build" / "stats-dark.svg").exists())
            self.assertIn("Now building", readme.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
