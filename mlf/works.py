"""Group records that describe the same mathematical result into works.

Signals (any one links two records):
  * the same paper id on the same site (arxiv.org/abs/<id>, aixiv.online/abs/<id>,
    hexagonmath.org/<id>) appearing in record_url / related_papers / references;
  * the same code location (repo + subdir); a bare repo root only links rows from
    different sources, and library directory/entry rows never link this way;
  * an explicit cross-source `related_records` link whose titles are not dissimilar;
  * very similar titles (token Jaccard >= 0.75, at least 4 tokens, same numbers,
    a shared proof assistant) in different sources;
  * `merge_works` in data/overrides/*.yaml.
Records listed in `split_works` are never linked automatically.

The work id is `W-` + first 10 hex chars of sha1(smallest member id), so it is
stable as long as the earliest member stays.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict

from .core import DIST_DIR, read_jsonl, record_files, write_jsonl
from .overrides import work_constraints

PAPER_PATTERNS = [
    ("arxiv", re.compile(r"arxiv\.org/(?:abs|pdf|html|src)/(\d{4}\.\d{4,5}|[a-z\-]+/\d{7})")),
    ("aixiv", re.compile(r"aixiv\.online/abs/(\d{4}\.\d{4,5})")),
    ("hexagon", re.compile(r"hexagonmath\.org/(\d{4}\.\d{4,5})")),
    ("zenodo", re.compile(r"zenodo\.org/records?/(\d+)")),
]

STOP = set("a an the of and in for to on with by from is are its via lean lean4 4 formalization "
           "formalisation formalized formalizing proof proofs theorem coq rocq agda isabelle".split())


def tokens(title: str) -> set[str]:
    t = re.sub(r"[^\w]+", " ", title.lower())
    return {w for w in t.split() if w not in STOP and len(w) > 1}


def numbers(title: str) -> set[str]:
    return set(re.findall(r"\d+", title))


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def paper_keys(r: dict) -> set[tuple[str, str]]:
    texts = [r.get("record_url", "")]
    # a directory of a big library cites background papers; those don't identify it
    if r.get("artifact_kind") != "library-module" and not r.get("subdir"):
        texts += r.get("related_papers", [])
        texts += [x.get("url", "") for x in r.get("references", []) if isinstance(x, dict)]
    keys = set()
    for t in texts:
        for name, pat in PAPER_PATTERNS:
            for m in pat.finditer(t or ""):
                keys.add((name, m.group(1)))
    return keys


MEGA_REPOS = {"https://github.com/openai/math", "https://github.com/LeanPool/lean-pool",
              "https://github.com/TauCetiProject/TauCeti"}


def code_key(r: dict):
    repo = (r.get("repo") or "").lower().rstrip("/")
    if not repo:
        return None
    sub = (r.get("subdir") or "").strip("/")
    if r.get("artifact_kind") in ("library-module", "library-entry"):
        return None  # directory / entry rows of big libraries are distinct by construction
    if repo in {m.lower() for m in MEGA_REPOS} and not sub:
        return None
    return (repo, sub)


class DSU:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def resolve_related(recs: list[dict]) -> None:
    """Rewrite URL-style related_records entries into record ids when we know the URL."""
    by_url = {}
    for r in recs:
        for k in ("record_url", "code_url"):
            if r.get(k):
                by_url.setdefault(r[k].rstrip("/"), r["id"])
    ids = {r["id"] for r in recs}
    for r in recs:
        out = []
        for item in r.get("related_records", []):
            m = re.search(r"https?://\S+", item)
            if item in ids:
                out.append(item)
            elif m and m.group(0).rstrip("/") in by_url and by_url[m.group(0).rstrip("/")] != r["id"]:
                out.append(by_url[m.group(0).rstrip("/")])
            else:
                out.append(item)
        if out:
            r["related_records"] = list(dict.fromkeys(out))


def assign_works() -> int:
    files = record_files()
    per_file = {p: read_jsonl(p) for p in files}
    recs = [r for rs in per_file.values() for r in rs]
    resolve_related(recs)
    by_id = {r["id"]: r for r in recs}
    merges, splits = work_constraints()
    dsu = DSU()
    for r in recs:
        dsu.find(r["id"])

    def link(a, b):
        if a in splits or b in splits or a == b:
            return
        dsu.union(a, b)

    index = defaultdict(list)
    for r in recs:
        for k in paper_keys(r):
            index[("paper",) + k].append(r["id"])
        ck = code_key(r)
        if ck:
            index[("code",) + ck].append(r["id"])
    for key, members in index.items():
        root_only = key[0] == "code" and key[-1] == ""
        for m in members[1:]:
            # rows pointing at the same repo *root* are only the same work across sources;
            # within one source they are usually different parts of one repository
            if root_only and by_id[m]["source"] == by_id[members[0]]["source"]:
                continue
            link(members[0], m)
    toks = {r["id"]: tokens(r.get("title", "")) for r in recs}
    for r in recs:
        for o in r.get("related_records", []):
            if (o in by_id and by_id[o]["source"] != r["source"]
                    and jaccard(toks[r["id"]], toks[o]) >= 0.3
                    and numbers(r["title"]) == numbers(by_id[o]["title"])):
                link(r["id"], o)
    # title similarity (blocked by first rare token to keep it cheap)
    buckets = defaultdict(list)
    for rid, t in toks.items():
        if len(t) >= 4:
            for w in sorted(t)[:3]:
                buckets[w].append(rid)
    for ids in buckets.values():
        if len(ids) > 200:
            continue
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if (by_id[a]["source"] != by_id[b]["source"] and jaccard(toks[a], toks[b]) >= 0.75
                        and set(by_id[a]["assistants"]) & set(by_id[b]["assistants"])
                        and numbers(by_id[a]["title"]) == numbers(by_id[b]["title"])):
                    link(a, b)
    for group in merges:
        for m in group[1:]:
            dsu.union(group[0], m)

    groups = defaultdict(list)
    for r in recs:
        groups[dsu.find(r["id"])].append(r["id"])
    works = []
    for root, members in groups.items():
        members.sort()
        wid = "W-" + hashlib.sha1(members[0].encode()).hexdigest()[:10]
        for m in members:
            by_id[m]["work_id"] = wid
        rs = [by_id[m] for m in members]
        rank = {"core": 0, "boundary": 1, "unscreened": 2, "excluded": 3}
        best = min(rs, key=lambda x: (rank.get(x["relevance"], 9), -len(x.get("summary", ""))))
        works.append({
            "work_id": wid,
            "title": best["title"],
            "relevance": best["relevance"],
            "subfields": list(dict.fromkeys(s for x in rs for s in x.get("subfields", []))),
            "assistants": list(dict.fromkeys(a for x in rs for a in x.get("assistants", []))),
            "sources": sorted({x["source"] for x in rs}),
            "records": members,
        })
    for p, rs in per_file.items():
        write_jsonl(p, rs)
    DIST_DIR.mkdir(exist_ok=True)
    with (DIST_DIR / "works.jsonl").open("w", encoding="utf-8") as fh:
        for w in sorted(works, key=lambda w: w["work_id"]):
            fh.write(json.dumps(w, ensure_ascii=False) + "\n")
    return len(works)
