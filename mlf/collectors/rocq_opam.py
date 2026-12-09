"""Rocq/Coq opam archive: packages whose `category:` tags are about logic.

Reads released/packages/*/*/opam from the Rocq opam repository and keeps the latest
version of each package whose category tag mentions logic, set theory, type theory,
lambda calculi or computability. Existing curated rows (`rocq:opam/<pkg>`) only get
version/homepage/licence refreshed.
"""
from __future__ import annotations

import re

SOURCES = ["rocq"]
MODE = "update"
REFRESH_FIELDS = {"ref", "license", "snapshot_date", "mirrors"}

REPOS = ["https://github.com/rocq-prover/opam", "https://github.com/coq/opam"]
CAT = re.compile(r"logic|lambda calcul|set theory|type theory|computab|foundations|ordinal", re.I)
NOT_LOGIC = re.compile(r"puzzles", re.I)   # "Miscellaneous/Logical Puzzles and Entertainment" (Sokoban, ...)

SUBFIELD_HINTS = [("set theory", "set-theory"), ("ordinal", "set-theory"), ("modal", "nonclassical-logic"),
                  ("intuitionistic", "nonclassical-logic"), ("lambda", "lambda-calculus"),
                  ("type theory", "type-theory"), ("computab", "computability"), ("proof theory", "proof-theory"),
                  ("model theory", "model-theory"), ("foundations", "foundations"), ("logic", "general-logic")]


def _str(field: str, text: str) -> str:
    m = re.search(rf'^{field}:\s*"""(.*?)"""', text, re.M | re.S)
    if m:
        return m.group(1).strip()
    m = re.search(rf'^{field}:\s*"((?:[^"\\]|\\.)*)"', text, re.M)
    return m.group(1) if m else ""


def _list(field: str, text: str) -> list[str]:
    m = re.search(rf"^{field}:\s*\[(.*?)\]", text, re.M | re.S)
    if m:
        return re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))
    s = _str(field, text)
    return [s] if s else []


def _vkey(v: str):
    # numeric parts sort before textual ones ("8.20" > "8.dev"); never compare int with str
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"[.\-+~]", v)]


def collect(ctx) -> list[dict]:
    root = None
    for repo in REPOS:
        try:
            root = ctx.clone(repo, sparse=["released/packages/"])
            break
        except Exception as e:
            ctx.log.append(f"clone {repo} failed: {e}")
    if root is None:
        raise RuntimeError("no opam repository reachable")
    out = []
    for pkgdir in sorted((root / "released" / "packages").iterdir()):
        versions = [d for d in pkgdir.iterdir() if (d / "opam").exists()]
        if not versions:
            continue
        latest = max(versions, key=lambda d: _vkey(d.name.split(".", 1)[-1]))
        text = (latest / "opam").read_text(encoding="utf-8", errors="ignore")
        tags = _list("tags", text)
        cats = [t.split(":", 1)[1] for t in tags if t.startswith("category:")]
        if not any(CAT.search(c) and not NOT_LOGIC.search(c) for c in cats):
            continue
        pkg = pkgdir.name
        version = latest.name.split(".", 1)[-1]
        synopsis = _str("synopsis", text)
        desc = re.sub(r"\s+", " ", _str("description", text))
        homepage = _str("homepage", text)
        dev = re.sub(r"^git\+", "", _str("dev-repo", text)).removesuffix(".git")
        repo = dev if dev.startswith("https://") else (homepage if "github.com" in homepage or "gitlab" in homepage else "")
        lowered = " ".join(cats).lower() + " " + synopsis.lower()
        subfields = list(dict.fromkeys(code for kw, code in SUBFIELD_HINTS if kw in lowered))
        out.append({
            "id": f"rocq:opam/{pkg}", "source": "rocq", "source_record_id": pkg,
            "record_url": f"https://github.com/rocq-prover/opam/tree/master/released/packages/{pkg}",
            "relevance": "unscreened", "relevance_basis": "opam category: " + "; ".join(cats),
            "subfields": subfields[:3], "title": f"{pkg} — {synopsis}" if synopsis else pkg,
            "authors": _list("authors", text), "summary": desc[:800] or synopsis,
            "tags": [t.split(":", 1)[1] for t in tags if t.startswith("keyword:")][:10],
            "assistants": ["rocq"], "assistant_evidence": "library", "artifact_kind": "library-entry",
            "code_host": re.sub(r"^https?://([^/]+)/.*$", r"\1", repo) if repo else "opam",
            "repo": repo, "ref": version, "code_url": repo or homepage,
            "license": " ".join(_list("license", text)), "ai_involvement": "human",
            "notes": "自动采集：opam 包，最新版本 " + version, "snapshot_date": ctx.snapshot,
        })
    ctx.log.append(f"{len(out)} logic-tagged opam packages")
    return out
