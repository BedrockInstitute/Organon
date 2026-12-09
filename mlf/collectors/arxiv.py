"""arXiv: new math.LO / cs.LO papers that mention a proof assistant (incremental).

Queries the export.arxiv.org Atom API for papers submitted in the last
MLF_ARXIV_DAYS days (default 14) in math.LO or cs.LO whose abstract or comments
mention a proof assistant. New papers are added with relevance `unscreened`;
existing records only get `published_date` filled in (REFRESH_FIELDS), so curated
rows are safe; records older than the window that still lack it are looked up by
id. Code links are taken from the abstract and comments.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import time
import xml.etree.ElementTree as ET

SOURCES = ["arxiv"]
MODE = "update"
REFRESH_FIELDS = {"published_date"}

API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

ASSISTANT_PATTERNS = [
    ("lean4", r"\bLean ?4\b|\bLean\b(?! (?:manufacturing|startup))|\bMathlib\b"),
    ("rocq", r"\bCoq\b|\bRocq\b"),
    ("agda", r"\bAgda\b"),
    ("isabelle", r"\bIsabelle\b"),
    ("metamath", r"\bMetamath\b"),
    ("mizar", r"\bMizar\b"),
    ("hol-light", r"\bHOL Light\b"),
    ("hol4", r"\bHOL4\b"),
]
KEYWORDS = ["Lean", "Coq", "Rocq", "Agda", "Isabelle", "Metamath", "Mizar", "HOL4",
            '"proof assistant"', "formalized", "formalised", "mechanized", "mechanised"]
CODE_RE = re.compile(r"https?://(?:github\.com|gitlab\.[\w.]+|zenodo\.org|doi\.org/10\.5281|www\.isa-afp\.org|isa-afp\.org)[^\s)\]}>,;\"']*")

# arXiv secondary class -> our subfield (rough first guess for unscreened rows)
MSC_HINTS = {"03C": "model-theory", "03D": "computability", "03E": "set-theory", "03F": "proof-theory",
             "03B": "general-logic", "03G": "algebraic-logic", "03H": "nonstandard-analysis"}


def day(s) -> str:
    """'2026-12-03T17:59:59Z' -> '2026-12-03'; '' when it is not a date."""
    s = str(s or "")[:10]
    return s if re.match(r"^\d{4}-\d{2}-\d{2}$", s) else ""


def build_query(days: int) -> str:
    end = dt.datetime.utcnow()
    start = end - dt.timedelta(days=days)
    rng = f"submittedDate:[{start:%Y%m%d%H%M} TO {end:%Y%m%d%H%M}]"
    kw = " OR ".join(f"abs:{k}" for k in KEYWORDS) + " OR " + " OR ".join(f"co:{k}" for k in KEYWORDS[:7])
    return f"(cat:math.LO OR cat:cs.LO) AND ({kw}) AND {rng}"


def parse_entry(e) -> dict:
    def t(path):
        x = e.find(path, NS)
        return re.sub(r"\s+", " ", x.text).strip() if x is not None and x.text else ""
    abs_url = t("a:id")
    m = re.search(r"(\d{4}\.\d{4,5}|[a-z\-]+/\d{7})(?:v\d+)?$", abs_url)
    aid = m.group(1) if m else re.sub(r"v\d+$", "", abs_url.rstrip("/").rsplit("/", 1)[-1])
    cats = [c.get("term") for c in e.findall("a:category", NS)]
    return {
        "aid": aid, "title": t("a:title"), "summary": t("a:summary"), "comment": t("arxiv:comment"),
        "published": t("a:published"), "authors": [t_.text.strip() for t_ in e.findall("a:author/a:name", NS)],
        "cats": cats, "doi": t("arxiv:doi"), "journal": t("arxiv:journal_ref"),
    }


def to_record(p: dict, snapshot: str) -> dict | None:
    text = f"{p['title']} {p['summary']} {p['comment']}"
    assistants = [code for code, pat in ASSISTANT_PATTERNS if re.search(pat, text)]
    if not assistants:
        return None
    codes = list(dict.fromkeys(u.rstrip(".") for u in CODE_RE.findall(text)))
    repo = next((u for u in codes if "github.com" in u or "gitlab" in u), "")
    if repo:
        m = re.match(r"(https?://[^/]+/[^/]+/[^/#?]+)", repo)
        repo = (m.group(1) if m else repo).removesuffix(".git")
    msc = re.findall(r"\b0[0-9][A-Z]\d\d\b", p["comment"])
    rec = {
        "id": f"arxiv:{p['aid']}",
        "source": "arxiv",
        "source_record_id": p["aid"],
        "record_url": f"https://arxiv.org/abs/{p['aid']}",
        "relevance": "unscreened",
        "relevance_basis": "arXiv 增量采集：分类 " + ", ".join(c for c in p["cats"] if c.endswith(".LO")) + " 且摘要/评论提到证明助手",
        "subfields": list(dict.fromkeys(MSC_HINTS[m[:3]] for m in msc if m[:3] in MSC_HINTS)),
        "title": p["title"],
        "authors": p["authors"],
        "summary": p["summary"][:800],
        "year": int(p["published"][:4]) if p["published"] else None,
        "published_date": day(p["published"]),
        "arxiv_classes": p["cats"],
        "msc2020": msc,
        "assistants": assistants,
        "assistant_evidence": "claimed",
        "artifact_kind": "repo" if repo else ("zenodo" if any("zenodo" in u for u in codes) else "not-found"),
        "code_host": re.sub(r"^https?://([^/]+)/.*$", r"\1", repo) if repo else "",
        "repo": repo,
        "code_url": codes[0] if codes else "",
        "related_papers": [f"https://doi.org/{p['doi']}"] if p["doi"] else [],
        "ai_involvement": "unknown",
        "notes": "；".join(x for x in [f"arXiv 评论：{p['comment']}" if p["comment"] else "",
                                       f"期刊：{p['journal']}" if p["journal"] else "", "自动采集，待人工筛选"] if x),
        "snapshot_date": snapshot,
    }
    return rec


def collect(ctx) -> list[dict]:
    days = int(os.environ.get("MLF_ARXIV_DAYS", "14"))
    q = build_query(days)
    out, start = [], 0
    while True:
        raw = ctx.get(API, {"search_query": q, "start": start, "max_results": 100,
                            "sortBy": "submittedDate", "sortOrder": "descending"})
        root = ET.fromstring(raw)
        entries = root.findall("a:entry", NS)
        for e in entries:
            rec = to_record(parse_entry(e), ctx.snapshot)
            if rec:
                out.append(rec)
        if len(entries) < 100:
            break
        start += 100
        time.sleep(3)  # arXiv API etiquette
    ctx.log.append(f"query window {days} days: {len(out)} candidate papers")
    out += backfill_dates(ctx, {r["id"] for r in out})
    return out


def backfill_dates(ctx, fresh: set[str]) -> list[dict]:
    """Partial records {id, published_date} for existing arXiv rows that lack the date."""
    from ..core import RECORDS_DIR, read_jsonl
    path = RECORDS_DIR / "arxiv.jsonl"
    # the id, not source_record_id: hand-collected rows store that as "arXiv:2205.09233"
    todo = [r["id"].split(":", 1)[1] for r in (read_jsonl(path) if path.exists() else [])
            if not r.get("published_date") and r["id"] not in fresh]
    out = []
    for i in range(0, len(todo), 100):
        time.sleep(3)
        try:
            raw = ctx.get(API, {"id_list": ",".join(todo[i:i + 100]), "max_results": 100})
        except Exception as e:  # noqa: BLE001 - a failed backfill must not lose the new papers
            ctx.log.append(f"date backfill stopped: {e}")
            break
        for e in ET.fromstring(raw).findall("a:entry", NS):
            p = parse_entry(e)
            if day(p["published"]):
                out.append({"id": f"arxiv:{p['aid']}", "published_date": day(p["published"])})
    if todo:
        ctx.log.append(f"published_date backfill: {len(out)}/{len(todo)} older papers")
    return out
