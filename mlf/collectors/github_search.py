"""GitHub search: repositories tagged with logic topics in proof-assistant languages.

Runs `topic:<t> language:<l>` searches (and a few keyword searches) through the GitHub
REST search API, keeps non-fork repositories whose primary language is a proof assistant
and whose URL does not already occur anywhere in data/records, and adds them as
`unscreened` rows of the `github-search` source. Rows a human marked `excluded` stay
and therefore block the repository from coming back.

Set GITHUB_TOKEN (Actions provides it) for 30 searches/minute; without it GitHub allows 10.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request

from .arxiv import day

SOURCES = ["github-search"]
MODE = "update"
REFRESH_FIELDS = {"snapshot_date", "platform_status", "published_date"}

API = "https://api.github.com/search/repositories"
TOPICS = ["set-theory", "model-theory", "mathematical-logic", "computability-theory", "computability",
          "recursion-theory", "proof-theory", "type-theory", "homotopy-type-theory", "univalent-foundations",
          "cubical-type-theory", "lambda-calculus", "modal-logic", "provability-logic", "first-order-logic",
          "intuitionistic-logic", "reverse-mathematics", "descriptive-set-theory", "large-cardinals", "forcing",
          "ordinals", "ordinal-notation", "incompleteness", "godel-incompleteness", "zfc", "new-foundations",
          "turing-machines", "busy-beaver", "constructive-mathematics", "realizability", "logic"]
LANGUAGES = {"Lean": "lean4", "Agda": "agda", "Rocq Prover": "rocq", "Coq": "rocq", "Isabelle": "isabelle",
             "Metamath": "metamath", "Mizar": "mizar", "Arend": "arend"}
KEYWORDS = ['"set theory"', '"model theory"', "forcing", "incompleteness", "ordinal", "computability",
            '"type theory"', "univalent", "ZFC", "\"Löwenheim\"", "Gödel"]
SUBFIELD = {"set-theory": "set-theory", "zfc": "set-theory", "large-cardinals": "set-theory", "forcing": "set-theory",
            "descriptive-set-theory": "set-theory", "ordinals": "set-theory", "new-foundations": "set-theory",
            "model-theory": "model-theory", "computability-theory": "computability", "computability": "computability",
            "recursion-theory": "computability", "turing-machines": "computability", "busy-beaver": "computability",
            "proof-theory": "proof-theory", "incompleteness": "proof-theory", "godel-incompleteness": "proof-theory",
            "ordinal-notation": "proof-theory", "type-theory": "type-theory", "homotopy-type-theory": "hott",
            "univalent-foundations": "hott", "cubical-type-theory": "hott", "lambda-calculus": "lambda-calculus",
            "modal-logic": "nonclassical-logic", "provability-logic": "nonclassical-logic",
            "intuitionistic-logic": "nonclassical-logic", "first-order-logic": "general-logic",
            "reverse-mathematics": "constructive-math", "constructive-mathematics": "constructive-math",
            "realizability": "constructive-math", "mathematical-logic": "general-logic", "logic": "general-logic"}


def _search(ctx, q: str, token: str | None) -> list[dict]:
    items, page = [], 1
    while page <= 10:  # the API returns at most 1000 results per query
        url = API + "?" + urllib.parse.urlencode({"q": q, "per_page": 100, "page": page})
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "mlf-collector"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
            data = json.loads(r.read())
        batch = data.get("items") or []
        items += batch
        if len(batch) < 100:
            break
        page += 1
        time.sleep(2.2 if token else 6.5)
    time.sleep(2.2 if token else 6.5)
    return items


TOPIC_ASSISTANT = {"lean": "lean4", "lean4": "lean4", "mathlib": "lean4", "mathlib4": "lean4", "agda": "agda",
                   "cubical-agda": "agda", "coq": "rocq", "rocq": "rocq", "rocq-prover": "rocq",
                   "isabelle": "isabelle", "isabelle-hol": "isabelle-hol", "metamath": "metamath", "mizar": "mizar"}


def assistant_of(it: dict) -> str | None:
    """Primary language first; GitHub often mislabels proof repos (e.g. Agda shown as Python), so fall back to topics."""
    if it.get("language") in LANGUAGES:
        return LANGUAGES[it["language"]]
    return next((TOPIC_ASSISTANT[t] for t in it.get("topics") or [] if t in TOPIC_ASSISTANT), None)


def known_repos() -> set[str]:
    from ..core import all_records
    out = set()
    for r in all_records():
        for k in ("repo", "code_url", "record_url"):
            m = re.match(r"https?://github\.com/([^/\s]+/[^/\s#?]+)", r.get(k) or "")
            if m:
                out.add(m.group(1).lower().removesuffix(".git"))
        for u in r.get("mirrors", []):
            m = re.match(r"https?://github\.com/([^/\s]+/[^/\s#?]+)", u)
            if m:
                out.add(m.group(1).lower())
    return out


def to_record(it: dict, hits: list[str], snapshot: str) -> dict:
    full = it["full_name"]
    topics = it.get("topics") or []
    subs = list(dict.fromkeys(SUBFIELD[t] for t in topics + hits if t in SUBFIELD))
    lic = (it.get("license") or {}).get("spdx_id") or ""
    return {
        "id": f"github-search:{full}", "source": "github-search", "source_record_id": full,
        "record_url": it["html_url"], "relevance": "unscreened",
        "relevance_basis": "GitHub 搜索命中：" + ", ".join(dict.fromkeys(hits)),
        "subfields": subs[:3], "title": full + (f" — {it['description']}" if it.get("description") else ""),
        "authors": [it["owner"]["login"]], "summary": it.get("description") or "",
        "year": int(it["created_at"][:4]) if it.get("created_at") else None, "tags": topics[:15],
        "published_date": day(it.get("created_at")),
        "assistants": [assistant_of(it) or "other"],
        "assistant_evidence": "files" if it.get("language") in LANGUAGES else "claimed",
        "artifact_kind": "repo", "code_host": "github.com", "repo": it["html_url"],
        "ref": it.get("default_branch") or "", "code_url": it["html_url"],
        "license": "" if lic == "NOASSERTION" else lic, "ai_involvement": "unknown",
        "platform_status": "archived" if it.get("archived") else "",
        "notes": f"自动采集：stars {it.get('stargazers_count', 0)}，最近推送 {str(it.get('pushed_at', ''))[:10]}；待人工筛选",
        "snapshot_date": snapshot,
    }


def collect(ctx) -> list[dict]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    seen = known_repos()
    own = _own_ids()
    found: dict[str, tuple[dict, list[str]]] = {}
    dates: dict[str, str] = {}
    queries = [(f"topic:{t} language:\"{l}\" fork:false", t) for t in TOPICS for l in LANGUAGES]
    queries += [(f"topic:{t} topic:{a} fork:false", t) for t in TOPICS for a in ("agda", "lean4", "coq", "rocq")]
    queries += [(f"{k} in:name,description language:\"{l}\" fork:false", k.strip('"')) for k in KEYWORDS
                for l in ("Lean", "Agda", "Rocq Prover", "Coq", "Isabelle")]
    for q, hit in queries:
        try:
            items = _search(ctx, q, token)
        except Exception as e:
            ctx.log.append(f"query failed ({q}): {e}")
            continue
        for it in items:
            if it.get("fork") or not assistant_of(it) or not it.get("size"):
                continue
            key = it["full_name"].lower()
            if key in seen:
                if key in own and day(it.get("created_at")):
                    dates[own[key]] = day(it.get("created_at"))
                continue
            found.setdefault(key, (it, []))[1].append(hit)
    ctx.log.append(f"{len(queries)} queries, {len(found)} repositories not yet in the list")
    return ([to_record(it, hits, ctx.snapshot) for it, hits in found.values()]
            + [{"id": rid, "published_date": d} for rid, d in dates.items()])


def _own_ids() -> dict[str, str]:
    """lower-case owner/name -> id of this source's existing rows (to refresh their published_date)."""
    from ..core import RECORDS_DIR, read_jsonl
    path = RECORDS_DIR / "github-search.jsonl"
    return {r["source_record_id"].lower(): r["id"] for r in (read_jsonl(path) if path.exists() else [])}
