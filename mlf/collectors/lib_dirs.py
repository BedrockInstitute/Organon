"""Large libraries (Mathlib, Tau Ceti, TypeTopology, agda-unimath, cubical, 1Lab, Coq-HoTT, UniMath).

For every library: shallow sparse clone of the scanned directories, then
  * existing directory rows get the current commit, commit date, pinned code_url and
    file counts (summaries and curation are left alone);
  * directories that have no row yet are added as `unscreened` rows so a human can
    decide whether they matter.
"""
from __future__ import annotations

from pathlib import Path

from . import EXT, count_files

SOURCES = ["mathlib", "tauceti", "typetopology", "agda-unimath", "agda-cubical", "1lab", "coq-hott", "unimath"]
MODE = "update"
REFRESH_FIELDS = {"commit", "commit_date", "code_url", "file_counts", "ref", "snapshot_date"}

LIBS = {
    "mathlib": {"repo": "https://github.com/leanprover-community/mathlib4", "ref": "master",
                "scan": ["Mathlib/ModelTheory", "Mathlib/Computability", "Mathlib/SetTheory"],
                "extra": ["Mathlib/Logic", "Mathlib/Order"], "assistant": "lean4"},
    "tauceti": {"repo": "https://github.com/TauCetiProject/TauCeti", "ref": "main",
                "scan": ["TauCeti/ModelTheory", "TauCeti/Computability", "TauCeti/SetTheory", "TauCeti/Logic"],
                "assistant": "lean4"},
    "typetopology": {"repo": "https://github.com/martinescardo/TypeTopology", "ref": "master",
                     "scan": ["source"], "assistant": "agda"},
    "agda-unimath": {"repo": "https://github.com/UniMath/agda-unimath", "ref": "master",
                     "scan": ["src"], "assistant": "agda"},
    "agda-cubical": {"repo": "https://github.com/agda/cubical", "ref": "master",
                     "scan": ["Cubical"], "assistant": "agda"},
    "1lab": {"repo": "https://github.com/the1lab/1lab", "ref": "main", "scan": ["src"], "assistant": "agda"},
    "coq-hott": {"repo": "https://github.com/HoTT/Coq-HoTT", "ref": "master", "scan": ["theories"], "assistant": "rocq"},
    "unimath": {"repo": "https://github.com/UniMath/UniMath", "ref": "master", "scan": ["UniMath"], "assistant": "rocq"},
}

TOP = "(顶层文件)"  # legacy Tau Ceti rows: only the files directly inside the parent directory


def _counts(root: Path, subdir: str) -> dict[str, int]:
    if subdir.endswith("/" + TOP):
        d = root / subdir[: -len(TOP) - 1]
        out: dict[str, int] = {}
        for p in d.glob("*"):
            for ext in sorted(EXT, key=len, reverse=True):
                if p.is_file() and p.name.endswith(ext):
                    out[EXT[ext]] = out.get(EXT[ext], 0) + 1
                    break
        return out
    d = root / subdir
    return count_files(d) if d.is_dir() else {}


def collect(ctx) -> list[dict]:
    from ..core import RECORDS_DIR, read_jsonl
    out = []
    for src, cfg in LIBS.items():
        path = RECORDS_DIR / f"{src}.jsonl"
        existing = read_jsonl(path) if path.exists() else []
        subdirs = {r.get("subdir", ""): r["id"] for r in existing if r.get("subdir")}
        sparse = cfg["scan"] + cfg.get("extra", []) + sorted(
            {s.split("/" + TOP)[0] for s in subdirs} - set(cfg["scan"]))
        try:
            root = ctx.clone(cfg["repo"], sparse=sparse, ref=cfg["ref"])
        except Exception as e:
            ctx.log.append(f"{src}: clone failed: {e}")
            continue
        commit, date = ctx.head(root)
        tree = f"{cfg['repo']}/tree/{commit}"
        for sd, rid in subdirs.items():
            fc = _counts(root, sd)
            if not fc:
                ctx.log.append(f"{src}: {sd} not found at {commit[:12]} (renamed or removed?)")
                continue
            out.append({"id": rid, "source": src, "commit": commit, "commit_date": date, "ref": cfg["ref"],
                        "code_url": f"{tree}/{sd.split('/' + TOP)[0]}", "file_counts": fc,
                        "snapshot_date": ctx.snapshot})
        for base in cfg["scan"]:
            for d in sorted(p for p in (root / base).iterdir() if p.is_dir() and not p.name.startswith(".")):
                sd = f"{base}/{d.name}"
                if sd in subdirs or any(s.startswith(sd + "/") for s in subdirs):
                    continue
                fc = count_files(d)
                if not fc:
                    continue
                out.append({
                    "id": f"{src}:{sd}", "source": src, "source_record_id": sd,
                    "record_url": f"{cfg['repo']}/tree/{cfg['ref']}/{sd}",
                    "relevance": "unscreened", "relevance_basis": "目录自动发现，待人工判断",
                    "title": f"{sd}", "assistants": [cfg["assistant"]], "assistant_evidence": "library",
                    "artifact_kind": "library-module", "code_host": "github.com", "repo": cfg["repo"],
                    "ref": cfg["ref"], "commit": commit, "commit_date": date, "subdir": sd,
                    "code_url": f"{tree}/{sd}", "file_counts": fc, "ai_involvement": "unknown",
                    "notes": "自动采集：新发现的目录", "snapshot_date": ctx.snapshot,
                })
        ctx.log.append(f"{src}: HEAD {commit[:12]} ({date})")
    return out
