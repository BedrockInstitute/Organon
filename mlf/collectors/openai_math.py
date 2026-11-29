"""OpenAI math repository: re-pin existing family rows to HEAD and flag new logic families.

Layout: lean/docs/<nnn>.md (one per result family: title, summary, scope, table of
ComparatorChallenges links), lean/ComparatorChallenges/<Name>.{lean,json} (challenge and
solution modules, target theorem, permitted axioms), lean/formalization.yaml.
Existing rows: every URL pinned to the old commit is rewritten to HEAD and the commit
fields are refreshed. Docs whose text matches logic keywords and have no row yet are
added as `unscreened`.
"""
from __future__ import annotations

import re

SOURCES = ["openai-math"]
MODE = "update"
REFRESH_FIELDS = {"commit", "commit_date", "code_url", "record_url", "related_papers", "related_records",
                  "snapshot_date"}

REPO = "https://github.com/openai/math"
LOGIC = re.compile(r"\b(model theor|set theor|ZFC|ZF\b|forcing|computab|recursive(ly)? enumerable|Turing|"
                   r"decidab|undecidab|Diophantine|ordinal|cardinal|categoricity|first-order|proof theor|"
                   r"lambda|type system|axiom of choice|continuum hypothesis|Borel)", re.I)


def collect(ctx) -> list[dict]:
    from ..core import RECORDS_DIR, read_jsonl
    root = ctx.clone(REPO, sparse=["lean/docs/", "lean/ComparatorChallenges/", "lean/formalization.yaml"])
    commit, date = ctx.head(root)
    existing = read_jsonl(RECORDS_DIR / "openai-math.jsonl")
    out, known = [], set()
    for r in existing:
        old = r.get("commit") or ""
        m = re.match(r"family-(\d+)", r["source_record_id"].replace("family ", "family-"))
        if m:
            known.add(int(m.group(1)))
        if not old or old == commit:
            continue
        upd = {"id": r["id"], "source": "openai-math", "commit": commit, "commit_date": date,
               "snapshot_date": ctx.snapshot}
        for k in ("code_url", "record_url"):
            if r.get(k):
                upd[k] = r[k].replace(old, commit)
        for k in ("related_papers", "related_records"):
            if r.get(k):
                upd[k] = [x.replace(old, commit) for x in r[k]]
        out.append(upd)
    for doc in sorted((root / "lean" / "docs").glob("*.md")):
        m = re.match(r"(\d+)", doc.stem)
        if not m or int(m.group(1)) in known:
            continue
        text = doc.read_text(encoding="utf-8", errors="ignore")
        if not LOGIC.search(text):
            continue
        n = int(m.group(1))
        title = next((l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("#")), f"family {n}")
        body = re.sub(r"\s+", " ", re.sub(r"^#.*$", "", text, flags=re.M)).strip()
        out.append({
            "id": f"openai-math:family-{n}", "source": "openai-math", "source_record_id": f"family {n}",
            "record_url": f"{REPO}/blob/{commit}/lean/docs/{doc.name}",
            "relevance": "unscreened", "relevance_basis": "OpenAI math 增量采集：文档命中逻辑关键词 " + LOGIC.search(text).group(0),
            "title": title, "authors": ["OpenAI（未具名内部模型）"], "summary": body[:800],
            "assistants": ["lean4"], "assistant_evidence": "files", "artifact_kind": "repo-subdir",
            "artifact_note": "GitHub 仓库子目录（大型多成果仓库）", "code_host": "github.com",
            "repo": REPO, "commit": commit, "commit_date": date,
            "code_url": f"{REPO}/blob/{commit}/lean/docs/{doc.name}",
            "ai_involvement": "ai-generated", "ai_note": "OpenAI 未具名内部前沿模型（结果与形式化）",
            "notes": "自动采集：Lean 子目录需从文档链接的 ComparatorChallenges/*.json 中的 solution module 确定",
            "snapshot_date": ctx.snapshot,
        })
    ctx.log.append(f"openai/math {commit[:12]}: {len(out)} rows (refresh + new)")
    return out
