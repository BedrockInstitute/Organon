"""Isabelle AFP: every entry under the topic Logic (and lambda calculi), from AFP metadata.

Reads metadata/entries/*.toml, metadata/authors.toml and thys/*/ROOT from the
GitHub mirror of afp-devel. Existing rows get authoritative title, authors, date,
abstract, licence and topics; new entries are added (relevance `unscreened` unless
the topic makes the decision obvious). Needs Python >= 3.11 (tomllib).
"""
from __future__ import annotations

import html
import re
from pathlib import Path

SOURCES = ["afp"]
MODE = "update"
REFRESH_FIELDS = {"title", "authors", "year", "summary", "license", "relevance_basis", "assistants",
                  "code_url", "snapshot_date", "commit", "commit_date"}

MIRROR = "https://github.com/isabelle-prover/mirror-afp-devel"
TOPIC_PREFIXES = ("Logic", "Computer science/Programming languages/Lambda calculi")

TOPIC_SUBFIELD = [
    ("Logic/Set theory", "set-theory", "core"),
    ("Logic/Proof theory", "proof-theory", "core"),
    ("Logic/Computability", "computability", "core"),
    ("Logic/General logic/Modal logic", "nonclassical-logic", "core"),
    ("Logic/General logic/Temporal logic", "nonclassical-logic", None),
    ("Logic/General logic/Paraconsistent logics", "nonclassical-logic", "core"),
    ("Logic/General logic/Logics of knowledge and belief", "nonclassical-logic", None),
    ("Logic/General logic/Classical first-order logic", "general-logic", "core"),
    ("Logic/General logic/Classical propositional logic", "general-logic", "core"),
    ("Logic/General logic/Decidability of theories", "general-logic", "core"),
    ("Logic/General logic/Mechanization of proofs", "general-logic", None),
    ("Logic/General logic", "general-logic", None),
    ("Logic/Philosophical aspects", "philosophical-logic", "core"),
    ("Logic/Rewriting", "rewriting", "boundary"),
    ("Computer science/Programming languages/Lambda calculi", "lambda-calculus", None),
]

LICENSE = {"bsd": "BSD-3-Clause", "lgpl": "LGPL-2.1"}

# `session Name (groups) in "dir" = Parent +`; names may be quoted
SESSION = re.compile(r'^\s*session\s+"?([\w.\-]+)"?[^=\n]*=\s*"?([\w.\-]+)"?', re.M)


def session_parents(roots: list[Path]) -> dict[str, str]:
    """session name -> parent session, over every AFP ROOT file."""
    out = {}
    for f in roots:
        for name, parent in SESSION.findall(f.read_text(errors="ignore")):
            out[name] = parent
    return out


def is_zf(session: str, parents: dict[str, str]) -> bool:
    """True if the session's ancestry reaches an Isabelle/ZF base session (ZF, ZF-Constructible, ...)."""
    seen = set()
    while session and session not in seen:
        if session == "ZF" or session.startswith("ZF-"):
            return True
        seen.add(session)
        session = parents.get(session)
    return False


def entry_logic(rootfile: Path, parents: dict[str, str]) -> str:
    if rootfile.exists():
        for name, parent in SESSION.findall(rootfile.read_text(errors="ignore")):
            if is_zf(parent, parents):
                return "isabelle-zf"
    return "isabelle-hol"


def person(name: str) -> str:
    """AFP sometimes stores "Last, First"; the list uses "First Last"."""
    parts = [x.strip() for x in name.split(",")]
    return f"{parts[1]} {parts[0]}" if len(parts) == 2 and all(parts) else name


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text or ""))).strip()


def collect(ctx) -> list[dict]:
    import tomllib

    root = ctx.clone(MIRROR, sparse=["metadata/", "thys/*/ROOT"])
    commit, date = ctx.head(root)
    authors = tomllib.loads((root / "metadata" / "authors.toml").read_text(encoding="utf-8"))
    parents = session_parents(sorted((root / "thys").glob("*/ROOT")))
    out = []
    for p in sorted((root / "metadata" / "entries").glob("*.toml")):
        meta = tomllib.loads(p.read_text(encoding="utf-8"))
        topics = meta.get("topics", [])
        if not any(t.startswith(TOPIC_PREFIXES) for t in topics):
            continue
        name = p.stem
        logic = entry_logic(root / "thys" / name / "ROOT", parents)
        subfields, rel = [], None
        for t in topics:
            for prefix, sf, r in TOPIC_SUBFIELD:
                if t.startswith(prefix):
                    if sf not in subfields:
                        subfields.append(sf)
                    rel = rel or r
                    break
        # authors, then contributors (AFP lists later co-authors of an entry as contributors)
        keys = list(meta.get("authors") or {}) + list(meta.get("contributors") or {})
        names = list(dict.fromkeys(person(authors.get(a, {}).get("name", a)) for a in keys))
        abstract = clean(meta.get("abstract", ""))
        d = meta.get("date")
        out.append({
            "id": f"afp:{name}", "source": "afp", "source_record_id": name,
            "record_url": f"https://www.isa-afp.org/entries/{name}.html",
            "relevance": rel or "unscreened",
            "relevance_basis": "AFP 主题 " + "; ".join(topics),
            "subfields": subfields,
            "title": clean(meta.get("title", name)), "authors": names,
            "summary": abstract[:800] + ("…" if len(abstract) > 800 else ""),
            "year": d.year if hasattr(d, "year") else (int(str(d)[:4]) if d else None),
            "assistants": [logic], "assistant_evidence": "library", "artifact_kind": "library-entry",
            "code_host": "isa-afp.org", "repo": MIRROR, "commit": commit, "commit_date": date,
            "subdir": f"thys/{name}",
            "code_url": f"https://www.isa-afp.org/browser_info/current/AFP/{name}/",
            "license": LICENSE.get(meta.get("license", ""), meta.get("license", "")),
            "ai_involvement": "human", "snapshot_date": ctx.snapshot,
        })
    ctx.log.append(f"{len(out)} AFP entries under Logic topics (mirror {commit[:12]})")
    return out
