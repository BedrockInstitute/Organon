"""Offline tests: schema validation, merge semantics and collector parsers."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mlf.core import merge_collected, normalize, validate_record  # noqa: E402
from mlf.collectors import _apply_update  # noqa: E402

GOOD = {
    "id": "arxiv:2601.00001", "source": "arxiv", "source_record_id": "2601.00001",
    "record_url": "https://arxiv.org/abs/2601.00001", "relevance": "core",
    "subfields": ["set-theory"], "title": "A test", "assistants": ["lean4"],
    "artifact_kind": "repo", "repo": "https://github.com/x/y", "commit": "a" * 40,
    "file_counts": {"lean4": 3}, "snapshot_date": "2026-11-29",
}


class ValidateTest(unittest.TestCase):
    def test_good(self):
        self.assertEqual(validate_record(dict(GOOD)), [])

    def test_bad_vocab_and_types(self):
        bad = dict(GOOD, relevance="maybe", subfields=["astrology"], commit="abc", year="2026",
                   file_counts={"lean": 1}, extra=1)
        errs = " ".join(validate_record(bad))
        for needle in ("relevance", "astrology", "commit", "year", "file_counts", "unknown field"):
            self.assertIn(needle, errs)

    def test_missing_required(self):
        r = dict(GOOD)
        del r["title"]
        self.assertTrue(any("title" in e for e in validate_record(r)))

    def test_id_prefix(self):
        self.assertTrue(validate_record(dict(GOOD, id="afp:Foo")))

    def test_normalize_drops_empty_and_orders(self):
        n = normalize({"title": "t", "id": "x:y", "notes": "", "tags": []})
        self.assertEqual(list(n), ["id", "title"])


class MergeTest(unittest.TestCase):
    def test_manual_fields_survive_replace(self):
        old = [dict(GOOD, relevance="boundary", manual_fields=["relevance"], work_id="W-1")]
        new = [dict(GOOD, title="new title")]
        out = merge_collected(old, new)
        self.assertEqual(out[0]["relevance"], "boundary")
        self.assertEqual(out[0]["title"], "new title")
        self.assertEqual(out[0]["work_id"], "W-1")

    def test_vanished_records_flagged(self):
        out = merge_collected([dict(GOOD)], [])
        self.assertIn("上游本次采集未返回此条", out[0]["notes"])

    def test_update_mode_respects_refresh_fields(self):
        old = [dict(GOOD, summary="curated")]
        part = [{"id": GOOD["id"], "summary": "auto", "commit": "b" * 40}]
        out, added = _apply_update(old, part, refresh={"commit"})
        self.assertEqual(out[0]["summary"], "curated")
        self.assertEqual(out[0]["commit"], "b" * 40)
        self.assertEqual(added, [])


ATOM = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
<entry>
<id>http://arxiv.org/abs/2611.01234v2</id>
<published>2026-11-20T10:00:00Z</published>
<title>Forcing in Lean: the independence of CH</title>
<summary>We formalize in Lean 4 the independence of the continuum hypothesis.
Code: https://github.com/example/forcing-lean.</summary>
<author><name>A. Author</name></author>
<arxiv:comment>12 pages; MSC 03E35, 03E40</arxiv:comment>
<category term="math.LO"/><category term="cs.LO"/>
</entry></feed>"""


class ArxivParserTest(unittest.TestCase):
    def test_parse(self):
        import xml.etree.ElementTree as ET
        from mlf.collectors import arxiv
        e = ET.fromstring(ATOM).find("a:entry", arxiv.NS)
        rec = arxiv.to_record(arxiv.parse_entry(e), "2026-11-29")
        self.assertEqual(rec["id"], "arxiv:2611.01234")
        self.assertEqual(rec["repo"], "https://github.com/example/forcing-lean")
        self.assertIn("lean4", rec["assistants"])
        self.assertEqual(rec["msc2020"], ["03E35", "03E40"])
        self.assertEqual(rec["subfields"], ["set-theory"])
        self.assertEqual(validate_record(normalize(rec)), [])


OPAM = '''opam-version: "2.0"
synopsis: "Zermelo-Fraenkel set theory in Coq"
description: """
A formalization of ZFC."""
authors: ["Jane Doe" "John Roe"]
homepage: "https://github.com/coq-community/zfc"
dev-repo: "git+https://github.com/coq-community/zfc.git"
license: "LGPL-2.1-or-later"
tags: [
  "category:Mathematics/Logic/Set theory"
  "keyword:ZFC"
]
'''


class OpamParserTest(unittest.TestCase):
    def test_fields(self):
        from mlf.collectors import rocq_opam as r
        self.assertEqual(r._str("synopsis", OPAM), "Zermelo-Fraenkel set theory in Coq")
        self.assertEqual(r._list("authors", OPAM), ["Jane Doe", "John Roe"])
        self.assertEqual(r._list("tags", OPAM)[0], "category:Mathematics/Logic/Set theory")
        self.assertIn("ZFC", r._str("description", OPAM))
        self.assertGreater(r._vkey("8.20.1"), r._vkey("8.9.0"))


class WorksTest(unittest.TestCase):
    def test_numbers_block_title_merge(self):
        from mlf.works import jaccard, numbers, tokens
        a = "Nonhalting and ZF-independence for a 207-state Turing machine"
        b = "Nonhalting and ZF-independence for a 209-state Turing machine"
        self.assertGreaterEqual(jaccard(tokens(a), tokens(b)), 0.75)
        self.assertNotEqual(numbers(a), numbers(b))


if __name__ == "__main__":
    unittest.main()


MM = """$(
###############################################################################
                PROPOSITIONAL CALCULUS
###############################################################################
$)
$(
#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#
                Recursively define primitive wffs
#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#*#
$)
  ax-mp $a |- ps $.
  mp2 $p |- ch $= ? $.
$(
###############################################################################
                ZF SET THEORY
###############################################################################
$)
  ax-ext $a |- x $.
  th1 $p |- y $= ? $.
  th2 $p |- z $= ? $.
"""


class MetamathOutlineTest(unittest.TestCase):
    def test_outline(self):
        from mlf.collectors.metamath import outline
        hs = {h["title"]: h for h in outline(MM)}
        self.assertEqual(hs["PROPOSITIONAL CALCULUS"]["p"], 1)
        self.assertEqual(hs["PROPOSITIONAL CALCULUS"]["a"], 1)
        self.assertEqual(hs["Recursively define primitive wffs"]["level"], 2)
        self.assertEqual(hs["ZF SET THEORY"]["p"], 2)


class SourcesConsistencyTest(unittest.TestCase):
    def test_collectors_exist(self):
        import importlib
        from mlf.collectors import COLLECTORS
        from mlf.core import sources
        srcs = sources()
        for s in srcs.values():
            c = s["collector"]
            if c != "manual":
                self.assertIn(c, COLLECTORS, s["slug"])
        for c in COLLECTORS:
            m = importlib.import_module(f"mlf.collectors.{c}")
            for slug in m.SOURCES:
                self.assertIn(slug, srcs, f"{c}: {slug}")


class PalomarParserTest(unittest.TestCase):
    def test_entry(self):
        from mlf.collectors.palomar import to_record
        e = {"id": "PALOMAR-2026-11-29-000068", "version": 2, "title": "T", "authors": [{"name": "A"}],
             "abstract": "x", "classification": {"arxiv": ["math.LO"], "msc2020": ["03E35", "03B35"]},
             "formalization": {"theorem_names": ["Foo.bar"]},
             "source": {"repository": "o/r", "commit": "c" * 40, "project_path": "formal"},
             "preservation": {"repositories": [{"fork_repository": "PalomarArchive/o--r--1"}]},
             "path": "entries/PALOMAR-2026-11-29-000068-v2.json",
             "published_at": "2026-11-29T11:34:12Z", "status": "registered", "trust": {"level": "high"}}
        r = normalize(to_record(e, "2026-11-30"))
        self.assertEqual(r["relevance"], "core")
        self.assertEqual(r["subfields"], ["set-theory"])
        self.assertEqual(r["code_url"], "https://github.com/o/r/tree/" + "c" * 40 + "/formal")
        self.assertEqual(len(r["mirrors"]), 2)
        self.assertEqual(validate_record(r), [])


class GithubSearchTest(unittest.TestCase):
    def test_record(self):
        from mlf.collectors.github_search import to_record
        it = {"full_name": "o/forcing", "html_url": "https://github.com/o/forcing", "description": "Forcing in Lean",
              "owner": {"login": "o"}, "created_at": "2026-01-02T00:00:00Z", "topics": ["forcing", "lean4"],
              "language": "Lean", "default_branch": "main", "license": {"spdx_id": "MIT"},
              "stargazers_count": 3, "pushed_at": "2026-11-01T00:00:00Z", "archived": False}
        r = normalize(to_record(it, ["forcing"], "2026-11-30"))
        self.assertEqual(r["id"], "github-search:o/forcing")
        self.assertEqual(r["subfields"], ["set-theory"])
        self.assertEqual(r["assistants"], ["lean4"])
        self.assertEqual(validate_record(r), [])


class DeepMindFormalPapersTest(unittest.TestCase):
    from mlf.collectors import deepmind_formal_papers as D

    P = {"slug": "arxiv-2612.00001", "arxiv_id": "2612.00001", "year": 2026, "repo_name": "formal-papers-2026",
         "repo_subdir": "arxiv/2612.00001/", "title": "Forcing over models of ZF", "authors": "A. B, C. D and E. F",
         "primary_category": "math.LO", "license_name": "CC BY 4.0", "loc": 10, "lean_files": 2,
         "theorem_count": 3, "axiom_tier": "standard", "megatheorem_count": 0, "has_errata": 0,
         "is_disproof": 0, "errata_count": 0}

    def test_classify(self):
        c = self.D.classify
        self.assertEqual(c(self.P, {"primary": "math.LO", "cats": ["math.LO"]}, "")[0], "core")
        p = dict(self.P, primary_category="math.GN", title="Spaces of functions")
        self.assertEqual(c(p, {"primary": "math.GN", "cats": ["math.GN", "math.LO"]}, "")[0], "boundary")
        p = dict(self.P, primary_category="math.GN", title="Cardinal invariants of the continuum")
        self.assertEqual(c(p, {"primary": "math.GN", "cats": ["math.GN", "math.LO"]}, "")[0], "core")
        p = dict(self.P, primary_category="cs.FL", title="Fast DFA minimisation")
        self.assertEqual(c(p, {"primary": "cs.FL", "cats": ["cs.FL", "cs.LO"]}, p["title"])[0], "unscreened")
        self.assertEqual(c(p, {"primary": "cs.FL", "cats": ["cs.FL", "cs.LO"]}, "modal logic of DFAs")[0], "boundary")
        self.assertIsNone(c(dict(self.P, primary_category="cs.CV"), {"primary": "cs.CV", "cats": ["cs.CV"]}, ""))

    def test_record_is_valid(self):
        r = self.D.paper_record(self.P, {"primary": "math.LO", "cats": ["math.LO"], "abstract": "We force."},
                                "core", "x", "leanprover/lean4:v4.36.0", "2026-12-07")
        self.assertEqual(validate_record(r), [])
        self.assertEqual(r["authors"], ["A. B", "C. D", "E. F"])
        self.assertIn("set-theory", r["subfields"])
        self.assertEqual(r["permitted_axioms"], ["propext", "Classical.choice", "Quot.sound"])

    def test_parse_arxiv(self):
        xml = (b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">'
               b'<entry><id>http://arxiv.org/abs/math/0512416v2</id><summary> a\n b </summary>'
               b'<arxiv:primary_category term="math.LO"/><category term="math.LO"/><category term="math.GN"/>'
               b'<arxiv:journal_ref>J. Symb. Log.</arxiv:journal_ref></entry></feed>')
        got = self.D.parse_arxiv(xml)
        self.assertEqual(got["math/0512416"]["cats"], ["math.LO", "math.GN"])
        self.assertEqual(got["math/0512416"]["abstract"], "a b")
        self.assertEqual(got["math/0512416"]["journal_ref"], "J. Symb. Log.")


class AfpHexagonTest(unittest.TestCase):
    def test_zf_ancestry(self):
        from mlf.collectors.afp import SESSION, is_zf
        roots = ('session "Transitive_Models" (AFP) = "ZF-Constructible" +\n'
                 'session Forcing (AFP) = Transitive_Models +\n'
                 'session "Independence_CH" (AFP) in "." = "Forcing" +\n'
                 'session Incompleteness (AFP) = "HOL-Library" +\n'
                 'session Loop = Loop +\n')
        parents = dict(SESSION.findall(roots))
        self.assertTrue(is_zf("Independence_CH", parents))
        self.assertTrue(is_zf("ZF", parents))
        self.assertFalse(is_zf("Incompleteness", parents))
        self.assertFalse(is_zf("Loop", parents))  # cycles terminate

    def test_names_and_entities(self):
        from mlf.collectors.afp import clean, person
        self.assertEqual(person("Kim, Yong-Dock"), "Yong-Dock Kim")
        self.assertEqual(person("Lawrence C. Paulson"), "Lawrence C. Paulson")
        self.assertEqual(clean("<p>G&ouml;del &mdash;  &lambda;</p>"), "Gödel — λ")

    def test_hexagon_cs_lo_filter(self):
        from mlf.collectors.hexagon import logic_listed
        self.assertTrue(logic_listed(["math.NT", "math.LO"]))
        self.assertTrue(logic_listed(["cs.LO", "math.OC"]))
        self.assertFalse(logic_listed(["math.NT", "cs.LO"]))
        self.assertFalse(logic_listed([]))


class CollectorRobustnessTest(unittest.TestCase):
    def test_rocq_version_key_mixed(self):
        from mlf.collectors.rocq_opam import _vkey
        vs = ["8.10.0", "8.9.1", "dev", "8.dev", "1.2+beta"]
        self.assertEqual(max(vs, key=_vkey), "dev" if _vkey("dev") > _vkey("8.10.0") else "8.10.0")
        self.assertGreater(_vkey("8.10.0"), _vkey("8.9.1"))

    def test_aixiv_list_fields(self):
        from mlf.collectors.aixiv import to_record
        p = {"aixiv_id": "2612.02559", "title": "A Lean 4 proof", "abstract": "We use Lean 4.",
             "repository": ["https://github.com/a/b", "https://zenodo.org/records/1"],
             "categories": ["math.LO"], "ai_process": {"models": ["GPT-6", "Claude"], "statement": None}}
        r = normalize(to_record(p, "2026-12-09"))
        self.assertEqual(r["code_url"], "https://github.com/a/b")
        self.assertEqual(r["repo"], "https://github.com/a/b")
        self.assertEqual(r["ai_note"], "GPT-6, Claude")
        self.assertEqual(validate_record(r), [])

    def test_arxiv_backoff(self):
        from unittest import mock
        from mlf.collectors import deepmind_formal_papers as D
        patcher = mock.patch.object(D.time, "sleep", lambda s: None)
        patcher.start()
        self.addCleanup(patcher.stop)
        class Ctx:
            def __init__(self, fails): self.fails = fails
            def get(self, url, retries=3):
                if self.fails:
                    self.fails -= 1
                    raise RuntimeError(f"GET {url} failed: HTTP Error 429: Unknown Error")
                return b"<feed/>"
        self.assertEqual(D.arxiv_query(Ctx(2), ["1"]), b"<feed/>")
        self.assertIsNone(D.arxiv_query(Ctx(99), ["1"]))
        class Boom:
            def get(self, url, retries=3): raise RuntimeError("HTTP Error 404: nope")
        with self.assertRaises(RuntimeError):
            D.arxiv_query(Boom(), ["1"])


class CollectorFixes20261210Test(unittest.TestCase):
    def test_aixiv_repository_objects(self):
        from mlf.collectors.aixiv import to_record
        p = {"aixiv_id": "2612.02559", "title": "Three gap theorem in Lean 4", "abstract": "Lean 4.",
             "repository": [{"url": "https://github.com/dkunert/three-gap-theorem-lean", "verified": True,
                             "stars": 2, "license": "MIT"}], "categories": ["math.LO"]}
        r = normalize(to_record(p, "2026-12-10"))
        self.assertEqual(r["code_url"], "https://github.com/dkunert/three-gap-theorem-lean")
        self.assertEqual(validate_record(r), [])
        r = to_record(dict(p, repository={"url": "https://github.com/a/b"}), "2026-12-10")
        self.assertEqual(r["repo"], "https://github.com/a/b")

    def test_rocq_puzzles_excluded(self):
        from mlf.collectors.rocq_opam import CAT, NOT_LOGIC
        ok = lambda c: bool(CAT.search(c) and not NOT_LOGIC.search(c))
        self.assertFalse(ok("Miscellaneous/Logical Puzzles and Entertainment"))
        self.assertTrue(ok("Mathematics/Logic/Modal logic"))

    def test_deepmind_title_fallback(self):
        from mlf.collectors import deepmind_formal_papers as D
        p = dict(DeepMindFormalPapersTest.P, title="2612.00001")
        r = D.paper_record(p, {"title": "Real title", "cats": ["math.LO"]}, "core", "x", "t", "2026-12-10")
        self.assertEqual(r["title"], "Real title")
        self.assertEqual(r["references"][0]["title"], "Real title")


class PublishedDateTest(unittest.TestCase):
    def test_day(self):
        from mlf.collectors.arxiv import day
        self.assertEqual(day("2026-12-03T17:59:59Z"), "2026-12-03")
        self.assertEqual(day("2026-12-03"), "2026-12-03")
        self.assertEqual(day(None), "")
        self.assertEqual(day("Dec 2026"), "")

    def test_collectors_fill_it(self):
        from mlf.collectors import aixiv, github_search, palomar
        r = aixiv.to_record({"aixiv_id": "2612.1", "title": "Lean 4 forcing", "published": "2026-12-04T08:00:00Z",
                             "categories": ["math.LO"]}, "2026-12-10")
        self.assertEqual(r["published_date"], "2026-12-04")
        it = {"full_name": "a/b", "html_url": "https://github.com/a/b", "owner": {"login": "a"},
              "created_at": "2026-12-05T01:02:03Z", "language": "Lean"}
        self.assertEqual(github_search.to_record(it, ["zfc"], "2026-12-10")["published_date"], "2026-12-05")
        self.assertEqual(palomar.registered("PALOMAR-2026-12-07-000004"), "2026-12-07")
        self.assertIn("published_date", palomar.REFRESH_FIELDS)

    def test_refresh_does_not_touch_curated_fields(self):
        old = [{"id": "arxiv:1", "title": "kept", "relevance": "core", "manual_fields": ["relevance"]}]
        new, added = _apply_update(old, [{"id": "arxiv:1", "published_date": "2026-12-01", "title": "x"}],
                                   {"published_date"})
        self.assertEqual((new[0]["published_date"], new[0]["title"], added), ("2026-12-01", "kept", []))

    def test_recent_section(self):
        from mlf.build import recent
        recs = [{"id": "s:1", "source": "arxiv", "relevance": "core", "title": "A | B", "record_url": "https://x/1",
                 "published_date": "2026-12-08", "snapshot_date": "2026-12-09"},
                {"id": "s:2", "source": "arxiv", "relevance": "core", "title": "old", "record_url": "https://x/2",
                 "published_date": "2026-11-01", "snapshot_date": "2026-12-09"}]
        out = "\n".join(recent(recs))
        self.assertIn("2026-12-03 至 2026-12-09", out)
        self.assertIn("A \\| B", out)
        self.assertNotIn("old", out)

    def test_arxiv_backfill_uses_bare_ids(self):
        import mlf.collectors.arxiv as A
        sent = []

        class Ctx:
            log = []

            def get(self, url, params=None, **k):
                sent.extend(params["id_list"].split(","))
                return b'<feed xmlns="http://www.w3.org/2005/Atom"/>'
        import mlf.core as C
        rows = [{"id": "arxiv:2205.09233", "source_record_id": "arXiv:2205.09233"},
                {"id": "arxiv:2611.35799", "source_record_id": "2611.35799"}]
        sleep, read, A.time.sleep, C.read_jsonl = A.time.sleep, C.read_jsonl, (lambda s: None), (lambda p: rows)
        try:
            A.backfill_dates(Ctx(), set())
        finally:
            A.time.sleep, C.read_jsonl = sleep, read
        self.assertEqual(sent, ["2205.09233", "2611.35799"])
