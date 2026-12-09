"""aiXiv: math.LO / cs.LO papers that mention a proof assistant and link code (incremental).

API (see https://aixiv.online/llms.txt): GET /api/v1/papers?category=<cat>&limit=<n>&offset=<k>
returns {"count", "total", "papers": [...]}; each paper has aixiv_id, url, title, abstract,
authors, categories, published, comments, repository, source{name,url}, ai_process{...}.
`repository` is often null — code links usually sit in `comments` or the abstract.
New papers are added as `unscreened`; existing rows are not modified.
"""
from __future__ import annotations

import re

from .arxiv import ASSISTANT_PATTERNS, CODE_RE, day

SOURCES = ["aixiv"]
MODE = "update"
REFRESH_FIELDS = {"published_date"}

API = "https://aixiv.online/api/v1/papers"
CATEGORIES = ["math.LO", "cs.LO"]
AI_LEVEL = {"ai-assisted": "ai-assisted", "ai-generated": "ai-generated", "human": "human",
            "mixed": "mixed", "ai-led": "ai-generated", "fully-ai": "ai-generated"}


def _strs(x) -> list[str]:
    """API fields that are a string, an object with a `url` (repository:
    {url, verified, stars, license, last_push}), or a list of either; or null."""
    if not x:
        return []
    if isinstance(x, list):
        return [s for i in x for s in _strs(i)]
    if isinstance(x, dict):
        return _strs(x.get("url") or x.get("name"))
    return [str(x)]


def to_record(p: dict, snapshot: str) -> dict | None:
    text = " ".join(" ".join(_strs(p.get(k))) for k in ("title", "abstract", "comments", "repository"))
    assistants = [code for code, pat in ASSISTANT_PATTERNS if re.search(pat, text)]
    codes = list(dict.fromkeys(u.rstrip(".") for u in CODE_RE.findall(text)))
    codes = list(dict.fromkeys(_strs(p.get("repository")) + codes))
    if not assistants or p.get("withdrawn"):
        return None
    repo = next((u for u in codes if "github.com" in u or "gitlab" in u), "")
    if repo:
        m = re.match(r"(https?://[^/]+/[^/]+/[^/#?]+)", repo)
        repo = (m.group(1) if m else repo).removesuffix(".git")
    aid = p["aixiv_id"]
    ai = p.get("ai_process") or {}
    src = p.get("source") or {}
    return {
        "id": f"aixiv:{aid}", "source": "aixiv", "source_record_id": aid,
        "record_url": p.get("url") or f"https://aixiv.online/abs/{aid}",
        "relevance": "unscreened",
        "relevance_basis": "aiXiv 增量采集：分类 " + ", ".join(p.get("categories") or []) + " 且提到证明助手",
        "title": p.get("title", aid), "authors": p.get("authors") or [],
        "summary": re.sub(r"\s+", " ", p.get("abstract") or "")[:800],
        "year": int(str(p["published"])[:4]) if p.get("published") else None,
        "published_date": day(p.get("published")),
        "arxiv_classes": p.get("categories") or [],
        "msc2020": re.findall(r"\b0[0-9][A-Z]\d\d\b", p.get("msc_class") or ""),
        "assistants": assistants, "assistant_evidence": "claimed",
        "artifact_kind": "repo" if repo else "not-found",
        "code_host": re.sub(r"^https?://([^/]+)/.*$", r"\1", repo) if repo else "",
        "repo": repo, "code_url": codes[0] if codes else "",
        "ai_involvement": AI_LEVEL.get(str(ai.get("contribution_level", "")).lower(), "unknown"),
        "ai_note": "; ".join(x for x in [", ".join(_strs(ai.get("models"))), " ".join(_strs(ai.get("statement")))] if x)[:500],
        "review_status": f"aiXiv reproduction_status: {p['reproduction_status']}" if p.get("reproduction_status") else "",
        "related_records": [f"{src.get('name')}: {src.get('url')}"] if src.get("url") else [],
        "notes": "自动采集，待人工筛选",
        "snapshot_date": snapshot,
    }


def collect(ctx) -> list[dict]:
    out, seen = [], set()
    for cat in CATEGORIES:
        offset = 0
        while True:
            data = ctx.get_json(API, {"category": cat, "limit": 100, "offset": offset})
            papers = data.get("papers") or []
            fresh = [p for p in papers if p.get("aixiv_id") not in seen]
            for p in fresh:
                seen.add(p["aixiv_id"])
                rec = to_record(p, ctx.snapshot)
                if rec:
                    out.append(rec)
            total = data.get("total") or 0
            offset += len(papers)
            if not fresh or not papers or offset >= total:
                break
        ctx.log.append(f"{cat}: {offset} papers scanned")
    ctx.log.append(f"{len(out)} papers mention a proof assistant")
    return out
