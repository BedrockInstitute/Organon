"""Lean Pool: project cards (LeanPool/projects/*.yaml) about logic.

Card keys: slug, title, summary, branch, entry_module, authors, source{url, github_repo,
commit}, license, status, provenance (AI/human/mix), main_declarations, main_results
[{declaration, informal, source_ref}], tags, msc. Rule: an MSC 03 code other than
03B35/03B70 -> core; 03B35/03B70 only, or logic-looking tags -> unscreened; otherwise
skipped. Existing rows get commit / declarations / status refreshed.
"""
from __future__ import annotations

import re

import yaml

from .palomar import classify

SOURCES = ["leanpool"]
MODE = "update"
REFRESH_FIELDS = {"commit", "commit_date", "code_url", "record_url", "main_declarations",
                  "platform_status", "snapshot_date"}

REPO = "https://github.com/LeanPool/lean-pool"
LOGIC_TAGS = re.compile(r"logic|lambda|type-theor|computab|turing|set-theor|model-theor|ordinal|"
                        r"cardinal|forcing|proof-theor|modal|formal-language|automat|decidab|godel|gödel", re.I)
PROVENANCE = {"human": "human", "ai": "ai-generated", "mix": "mixed"}


def collect(ctx) -> list[dict]:
    root = ctx.clone(REPO, sparse=["LeanPool/projects/"])
    commit, date = ctx.head(root)
    out = []
    for p in sorted((root / "LeanPool" / "projects").glob("*.yaml")):
        card = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        msc = [str(m) for m in card.get("msc") or []]
        tags = [str(t) for t in card.get("tags") or []]
        rel, basis, subs = classify(msc)
        if rel != "core":
            if not (any(m.startswith("03") for m in msc) or any(LOGIC_TAGS.search(t) for t in tags)):
                continue
            basis = "Lean Pool 增量采集：标签/MSC 提示可能与逻辑相关，待人工判断"
        slug = card.get("slug") or p.stem
        module = card.get("entry_module") or ""
        sub = module.replace(".", "/") if module.startswith("LeanPool.") else ""
        src = card.get("source") or {}
        upstream = f"https://github.com/{src['github_repo']}" if src.get("github_repo") else src.get("url", "")
        out.append({
            "id": f"leanpool:{slug}", "source": "leanpool", "source_record_id": slug,
            "record_url": f"{REPO}/blob/{commit}/LeanPool/projects/{p.name}",
            "relevance": rel, "relevance_basis": basis, "subfields": subs,
            "title": card.get("title") or slug,
            "authors": [str(a) for a in card.get("authors") or []],
            "summary": card.get("summary") or "", "msc2020": msc, "tags": tags,
            "assistants": ["lean4"], "assistant_evidence": "files", "artifact_kind": "repo-subdir",
            "artifact_note": "GitHub 仓库子目录（Lean Pool 单仓库集中维护）", "code_host": "github.com",
            "repo": REPO, "commit": commit, "commit_date": date, "subdir": sub,
            "code_url": f"{REPO}/tree/{commit}/{sub}" if sub else f"{REPO}/tree/{commit}",
            "mirrors": [upstream] if upstream.startswith("http") else [],
            "main_declarations": [str(d) for d in card.get("main_declarations") or []],
            "scope": "; ".join(f"{r.get('declaration')}: {r.get('informal')}" for r in card.get("main_results") or [])[:2000],
            "ai_involvement": PROVENANCE.get(str(card.get("provenance", "")).lower(), "unknown"),
            "ai_note": f"provenance: {card.get('provenance')}" if card.get("provenance") else "",
            "review_status": f"Lean Pool status: {card.get('status')}" if card.get("status") else "",
            "platform_status": str(card.get("status") or ""),
            "license": str(card.get("license") or ""),
            "notes": f"branch: {card['branch']}" if card.get("branch") else "",
            "snapshot_date": ctx.snapshot,
        })
    ctx.log.append(f"lean-pool {commit[:12]}: {len(out)} logic-related cards")
    return out
