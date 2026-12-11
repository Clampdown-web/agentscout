"""Tests for build_noindex_list.py (gentle cut, Dec 2 2026). Run: python3 scripts/test_noindex_list.py"""
import json, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build_noindex_list as NL
_cwd = os.getcwd(); os.chdir(ROOT)
import build_extras  # noqa: F401  loads once from the repo root; revert() re-imports it inside a temp dir
os.chdir(_cwd)

B = NL.B
HEAD = '<!doctype html>\n<html lang="en"><head>\n<meta charset="utf-8">'
SM = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      f'  <url><loc>{B}</loc><lastmod>2026-12-01</lastmod></url>\n'
      f'  <url><loc>{B}tasks/a.html</loc><lastmod>2026-12-01</lastmod></url>\n'
      f'  <url><loc>{B}bot-templates/b.html</loc><lastmod>2026-11-30</lastmod></url>\n'
      f'  <url><loc>{B}tools/c.html</loc><lastmod>2026-11-29</lastmod></url>\n</urlset>\n')


class T(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd(); self.d = tempfile.mkdtemp(); os.chdir(self.d)
        for p in ("tasks", "bot-templates", "tools", "data"): os.makedirs(p)
        open("index.html", "w").write(HEAD + "</head>")
        open("tasks/a.html", "w").write(HEAD + "</head>")
        open("tools/c.html", "w").write(HEAD + "</head>")
        open("bot-templates/b.html", "w").write(HEAD.replace("<head>", '<head>\n<meta name="robots" content="index,follow">') + "</head>")
        open("sitemap.xml", "w").write(SM); open("sitemap-core.xml", "w").write(SM)
        json.dump({"pages": [{"url": B + "tasks/a.html", "group": "task", "lastmod": "2026-12-01"},
                             {"url": B + "bot-templates/b.html", "group": "bot-template", "lastmod": "2026-11-30"},
                             {"url": B + "tools/c.html", "group": "tool", "lastmod": "2026-11-29"}]}, open("data/noindex_list.json", "w"))
        self.before = {f: open(f).read() for f in ("tasks/a.html", "bot-templates/b.html", "tools/c.html", "sitemap.xml")}

    def tearDown(self): os.chdir(self.old)

    def test_apply_is_idempotent_and_checked(self):
        r = NL.apply(quiet=True); self.assertEqual(r["newly_noindexed"], 3)
        self.assertEqual(NL.apply(quiet=True)["newly_noindexed"], 0)
        self.assertEqual(NL.check(), [])
        for f in ("tasks/a.html", "bot-templates/b.html", "tools/c.html"):
            s = open(f).read(); self.assertEqual(s.count('name="robots"'), 1); self.assertIn("noindex,follow", s)
        sm = open("sitemap.xml").read(); self.assertIn(B + "</loc>", sm); self.assertNotIn("tasks/a.html", sm)
        self.assertNotIn("tasks/a.html", open("sitemap-core.xml").read())

    def test_check_flags_indexable_page(self):
        self.assertEqual(len(NL.check()), 6)  # not noindex and still in the sitemap, for each of 3 pages

    def test_canonical_untouched_and_revert_restores(self):
        NL.apply(quiet=True); NL.revert()
        for f, s in self.before.items():
            if f == "sitemap.xml":
                self.assertEqual(sorted(l for l in open(f).read().splitlines() if "<loc>" in l), sorted(l for l in s.splitlines() if "<loc>" in l))
            else:
                self.assertEqual(open(f).read(), s, f)
        self.assertEqual(NL.urls(), [])


if __name__ == "__main__":
    unittest.main()
