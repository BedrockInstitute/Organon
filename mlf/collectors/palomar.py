"""Palomar registry: new or updated registrations in logic (incremental).

API: https://data.palomar-registry.org/api/v1/results with filters msc=03 (prefix),
arxiv=math.LO, arxiv=cs.LO, order=registered, from=YYYY-MM-DD; pages of <= 25 via the
opaque `next` cursor (HTTP 409 = registry changed, restart). Each entry has id, version,
title, authors[{name}], abstract, classification{arxiv, msc2020}, formalization
{theorem_names}, source{repository, commit, project_path}, preservation{repositories
[{fork_repository}]}, published_at, status, trust{level}.

Rule (as in the first collection): an MSC 03 code other than 03B35/03B70 -> core;
otherwise unscreened. Existing rows only get status/version and published_date refreshed.
"""
from __future__ import annotations

import datetime as dt
import os
import re

from .arxiv import day

SOURCES = ["palomar"]
MODE = "update"
REFRESH_FIELDS = {"platform_status", "source_record_id", "record_url", "snapshot_date", "published_date"}

API = "https://data.palomar-registry.org/api/v1/results"
FILTERS = [{"msc": "03"}, {"arxiv": "math.LO"}, {"arxiv": "cs.LO"}]
MSC_SUBFIELD = {"03B": "general-logic", "03C": "model-theory", "03D": "computability", "03E": "set-theory",
                "03F": "proof-theory", "03G": "algebraic-logic", "03H": "nonstandard-analysis"}
TOOLING = {"03B35", "03B70"}  # "mechanization of proofs" / "logic in CS": used as a formalization tag


def classify(msc: list[str]) -> tuple[str, str, list[str]]:
    logic = [m for m in msc if m.startswith("03") and m not in TOOLING]
    subs = list(dict.fromkeys(MSC_SUBFIELD[m[:3]] for m in logic if m[:3] in MSC_SUBFIELD))
    if logic:
        return "core", "MSC " + ", ".join(logic), subs
    return "unscreened", "Palomar 增量采集：仅有 math.LO/cs.LO 或 03B35/03B70，待人工判断", subs


def registered(pid: str) -> str:
    """First registration date from the id (PALOMAR-2026-12-07-000004); published_at is per version."""
    m = re.match(r"PALOMAR-(\d{4}-\d{2}-\d{2})-", pid)
    return m.group(1) if m else ""


def to_record(e: dict, snapshot: str) -> dict:
    cls = e.get("classification") or {}
    msc = cls.get("msc2020") or []
    rel, basis, subs = classify(msc)
    src = e.get("source") or {}
    repo = f"https://github.com/{src['repository']}" if src.get("repository") else ""
    commit = src.get("commit") or ""
    sub = src.get("project_path") or ""
    forks = [r.get("fork_repository") for r in (e.get("preservation") or {}).get("repositories", []) if r.get("fork_repository")]
    v = e.get("version") or 1
    pid = e["id"]
    return {
        "id": f"palomar:{pid}", "source": "palomar", "source_record_id": f"{pid} v{v}",
        "record_url": f"https://palomar-registry.org/entry?id={pid}&version={v}",
        "relevance": rel, "relevance_basis": basis, "subfields": subs,
        "title": e.get("title") or pid,
        "authors": [a.get("name") for a in e.get("authors") or [] if a.get("name")],
        "summary": (e.get("abstract") or "")[:800],
        "year": int(e["published_at"][:4]) if e.get("published_at") else None,
        "published_date": registered(pid) or day(e.get("published_at")),
        "arxiv_classes": cls.get("arxiv") or [], "msc2020": msc,
        "assistants": ["lean4"], "assistant_evidence": "files",
        "artifact_kind": "repo", "artifact_note": "GitHub 仓库（固定提交快照）", "code_host": "github.com",
        "repo": repo, "commit": commit if len(commit) == 40 else "", "subdir": sub,
        "code_url": f"{repo}/tree/{commit}/{sub}".rstrip("/") if repo and commit else repo,
        "mirrors": ([f"https://data.palomar-registry.org/{e['path']}"] if e.get("path") else [])
                   + [f"https://github.com/{f}" for f in forks],
        "main_declarations": (e.get("formalization") or {}).get("theorem_names") or [],
        "review_status": f"Palomar trust: {(e.get('trust') or {}).get('level', '')}".strip(),
        "platform_status": e.get("status") or "",
        "notes": "；".join(x for x in [f"Palomar published_at {e['published_at']}" if e.get("published_at") else "",
                                       "PalomarArchive 存档 fork " + ", ".join(forks) if forks else "",
                                       "自动采集"] if x),
        "snapshot_date": snapshot,
    }


def _pages(ctx, params: dict):
    cursor, restarted = None, False
    while True:
        q = dict(params, **({"cursor": cursor} if cursor else {}))
        try:
            data = ctx.get_json(API, q)
        except RuntimeError as e:
            if "409" in str(e) and not restarted:
                cursor, restarted = None, True
                continue
            raise
        yield from data.get("entries") or []
        cursor = data.get("next")
        if not cursor:
            return


def collect(ctx) -> list[dict]:
    days = int(os.environ.get("MLF_PALOMAR_DAYS", "10"))
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    out = {}
    for f in FILTERS:
        n = 0
        for e in _pages(ctx, dict(f, order="registered", **{"from": since})):
            out[e["id"]] = to_record(e, ctx.snapshot)
            n += 1
        ctx.log.append(f"{f}: {n} entries since {since}")
    return list(out.values())
