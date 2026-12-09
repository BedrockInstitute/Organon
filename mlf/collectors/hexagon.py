"""Hexagon (experimental): math.LO / cs.LO works that mention a proof assistant.

Uses Hexagon's arXiv-compatible Atom endpoint https://hexagonmath.org/api/query
(search_query=cat:math.LO, start, max_results) and the same parser as the arXiv
collector. Hexagon authors often add cs.LO merely to flag "formalized", so a work
listed only under cs.LO is kept only when cs.LO is its primary class. Hexagon also has a JSON API (/api/v1/works, spec at /api/v1/openapi.json);
switch to it once its parameters are confirmed. New works are added as `unscreened`.
"""
from __future__ import annotations

import time
import xml.etree.ElementTree as ET

from .arxiv import NS, parse_entry, to_record as arxiv_record

SOURCES = ["hexagon"]
MODE = "update"
REFRESH_FIELDS = {"published_date"}

API = "https://hexagonmath.org/api/query"


def logic_listed(cats: list[str]) -> bool:
    return "math.LO" in cats or (bool(cats) and cats[0] == "cs.LO")


def collect(ctx) -> list[dict]:
    out, seen = [], set()
    for cat in ("math.LO", "cs.LO"):
        start = 0
        while True:
            raw = ctx.get(API, {"search_query": f"cat:{cat}", "start": start, "max_results": 100})
            entries = ET.fromstring(raw).findall("a:entry", NS)
            for e in entries:
                p = parse_entry(e)
                if p["aid"] in seen:
                    continue
                seen.add(p["aid"])
                if not logic_listed(p["cats"]):
                    continue
                rec = arxiv_record(p, ctx.snapshot)
                if not rec:
                    continue
                rec.update({
                    "id": f"hexagon:{p['aid']}", "source": "hexagon", "source_record_id": p["aid"],
                    "record_url": f"https://hexagonmath.org/{p['aid']}",
                    "relevance_basis": rec["relevance_basis"].replace("arXiv", "Hexagon"),
                })
                out.append(rec)
            if len(entries) < 100:
                break
            start += 100
            time.sleep(1)
    ctx.log.append(f"{len(seen)} works scanned, {len(out)} mention a proof assistant")
    return out
