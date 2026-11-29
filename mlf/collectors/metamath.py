"""Metamath set.mm: refresh the commit and per-section theorem counts of existing rows.

set.mm marks its outline with comment headers:
    $( ####...  PART  ####... $)      (major part)
    $( #*#*...  CHAPTER  #*#*... $)
    $( =-=-...  SECTION  =-=-... $)
    $( -.-....  SUBSECTION ... $)
Each existing `metamath:` row whose title (case-insensitive, ignoring a leading
"set.mm " / part number) equals a header title gets `size_note` = number of $p
(theorems) and $a (axioms/definitions) statements below that header; all rows from
set.mm get the current commit. New sections are not added automatically.
"""
from __future__ import annotations

import re

SOURCES = ["metamath"]
MODE = "update"
REFRESH_FIELDS = {"commit", "commit_date", "size_note", "snapshot_date"}

REPO = "https://github.com/metamath/set.mm"
LEVELS = [("####", 1), ("#*#*", 2), ("=-=-", 3), ("-.-.", 4)]
HEADER = re.compile(r"\$\(\s*\n\s*(####|#\*#\*|=-=-|-\.-\.)[^\n]*\n(.*?)\n\s*\1[^\n]*\n", re.S)
STMT = re.compile(r"\$([pa])\s")


def outline(text: str) -> list[dict]:
    """Return [{title, level, p, a}] for every header, counting statements up to the
    next header of the same or higher level."""
    heads = []
    for m in HEADER.finditer(text):
        level = dict(LEVELS)[m.group(1)]
        title = re.sub(r"\s+", " ", m.group(2)).strip()
        heads.append({"title": title, "level": level, "start": m.end()})
    for i, h in enumerate(heads):
        end = len(text)
        for later in heads[i + 1:]:
            if later["level"] <= h["level"]:
                end = later["start"]
                break
        chunk = text[h["start"]:end]
        kinds = STMT.findall(chunk)
        h["p"], h["a"] = kinds.count("p"), kinds.count("a")
    return heads


def _norm(t: str) -> str:
    t = t.lower()
    t = re.sub(r"^(set\.mm|iset\.mm)\s*[:\-–—]?\s*", "", t)
    t = re.sub(r"^(part|chapter|section)\s+\d+\s*[:.\-–—]?\s*", "", t)
    return re.sub(r"[^\w]+", " ", t).strip()


def collect(ctx) -> list[dict]:
    from ..core import RECORDS_DIR, read_jsonl
    existing = read_jsonl(RECORDS_DIR / "metamath.jsonl") if (RECORDS_DIR / "metamath.jsonl").exists() else []
    root = ctx.clone(REPO, sparse=["set.mm", "iset.mm"], ref="develop")
    commit, date = ctx.head(root)
    heads = {}
    for db in ("set.mm", "iset.mm"):
        f = root / db
        if f.exists():
            for h in outline(f.read_text(encoding="utf-8", errors="ignore")):
                heads.setdefault((db, _norm(h["title"])), h)
    out, matched = [], 0
    for r in existing:
        if r.get("repo", "").rstrip("/") != REPO:
            continue
        db = "iset.mm" if "iset" in r["id"] else "set.mm"
        upd = {"id": r["id"], "source": "metamath", "commit": commit, "commit_date": date,
               "snapshot_date": ctx.snapshot}
        h = heads.get((db, _norm(r.get("title", ""))))
        if h:
            matched += 1
            upd["size_note"] = f"{h['p']} 条定理（$p），{h['a']} 条公理/定义（$a）；按 {commit[:12]} 统计"
        out.append(upd)
    ctx.log.append(f"set.mm {commit[:12]}: {len(heads)} headers, {matched}/{len(out)} rows matched by title")
    return out
