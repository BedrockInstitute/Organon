"""Automatic collectors.

Each collector module exposes

    SOURCES: list[str]                 # source slugs it writes
    MODE: "replace" | "update"         # see below
    def collect(ctx: Context) -> list[dict]

* replace — the collector returns complete records for its source; they are merged
  with the existing file by `core.merge_collected` (fields in `manual_fields` and
  `work_id` survive; records that vanished upstream are kept and flagged).
* update  — the collector returns partial records `{"id": ..., <fields>}`; existing
  records get those fields updated (except `manual_fields`; and only the fields in the
  module's optional REFRESH_FIELDS set), unknown ids are added as new records and must
  then be complete (they are validated). Incremental sources (arXiv, Palomar...) use
  this mode with a small REFRESH_FIELDS so curated text is never overwritten.

Run: python -m mlf collect <name>... | --all | --list   [--dry-run]
Collectors need network access; they are meant to run in GitHub Actions
(.github/workflows/update.yml) or on a machine with normal internet access.
"""
from __future__ import annotations

import importlib
import json
import os
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..core import RECORDS_DIR, merge_collected, read_jsonl, today, validate_record, write_jsonl

COLLECTORS = ["palomar", "arxiv", "aixiv", "hexagon", "openai_math", "leanpool", "lib_dirs", "afp", "rocq_opam", "metamath", "github_search", "deepmind_formal_papers"]

UA = "math-logic-formalizations-collector/1.0 (+https://github.com/BedrockInstitute)"


@dataclass
class Context:
    workdir: Path
    snapshot: str = field(default_factory=today)
    dry_run: bool = False
    log: list = field(default_factory=list)

    # ---------------- HTTP
    def get(self, url: str, params: dict | None = None, accept: str = "*/*", retries: int = 3) -> bytes:
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
        last = None
        for i in range(retries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    return resp.read()
            except Exception as e:  # pragma: no cover - network
                last = e
                time.sleep(2 * (i + 1))
        raise RuntimeError(f"GET {url} failed: {last}")

    def get_json(self, url: str, params: dict | None = None):
        return json.loads(self.get(url, params, accept="application/json"))

    # ---------------- git
    def clone(self, repo: str, sparse: list[str] | None = None, ref: str | None = None) -> Path:
        """Shallow, blobless clone; with `sparse`, only those paths are checked out."""
        name = repo.rstrip("/").split("/")[-2] + "__" + repo.rstrip("/").split("/")[-1]
        dest = self.workdir / name
        if dest.exists():
            return dest
        cmd = ["git", "clone", "--depth", "1", "--filter=blob:none"]
        if sparse:
            cmd.append("--sparse")
        if ref:
            cmd += ["--branch", ref]
        subprocess.run(cmd + [repo, str(dest)], check=True, capture_output=True)
        if sparse:
            subprocess.run(["git", "-C", str(dest), "sparse-checkout", "set", "--no-cone", *sparse],
                           check=True, capture_output=True)
        return dest

    @staticmethod
    def head(repo_dir: Path) -> tuple[str, str]:
        out = subprocess.run(["git", "-C", str(repo_dir), "log", "-1", "--format=%H%n%cI"],
                             check=True, capture_output=True, text=True).stdout.split()
        return out[0], out[1]


EXT = {".lean": "lean4", ".v": "rocq", ".agda": "agda", ".lagda": "agda", ".lagda.md": "agda",
       ".thy": "isabelle-hol", ".mm": "metamath", ".miz": "mizar", ".ml": "hol-light", ".ard": "arend",
       ".rzk": "rzk", ".rzk.md": "rzk", ".ctt": "cubicaltt", ".ny": "narya"}


def count_files(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for p in path.rglob("*"):
        if not p.is_file():
            continue
        name = p.name
        for ext in sorted(EXT, key=len, reverse=True):
            if name.endswith(ext):
                out[EXT[ext]] = out.get(EXT[ext], 0) + 1
                break
    return out


def _apply_update(existing: list[dict], partial: list[dict], refresh=None) -> tuple[list[dict], list[str]]:
    """`refresh`: fields that may change on existing records (None = all)."""
    by = {r["id"]: r for r in existing}
    added = []
    for p in partial:
        r = by.get(p["id"])
        if r is None:
            by[p["id"]] = dict(p)
            added.append(p["id"])
            continue
        locked = set(r.get("manual_fields", []))
        for k, v in p.items():
            if refresh is not None and k not in refresh:
                continue
            if k not in locked and v not in (None, "", [], {}):
                r[k] = v
    return list(by.values()), added


def run(args: list[str]) -> int:
    if not args or "--list" in args:
        for c in COLLECTORS:
            m = importlib.import_module(f".{c}", __name__)
            print(f"{c:12s} mode={m.MODE:7s} sources={','.join(m.SOURCES)}  {(m.__doc__ or '').strip().splitlines()[0]}")
        return 0
    dry = "--dry-run" in args
    names = COLLECTORS if "--all" in args else [a for a in args if not a.startswith("--")]
    status = 0
    workdir = Path(os.environ.get("MLF_WORKDIR") or tempfile.mkdtemp(prefix="mlf-"))
    workdir.mkdir(parents=True, exist_ok=True)
    for name in names:
        mod = importlib.import_module(f".{name}", __name__)
        ctx = Context(workdir=workdir, dry_run=dry)
        print(f"== {name}")
        try:
            got = mod.collect(ctx)
        except Exception as e:  # keep the other collectors running
            print(f"   FAILED: {e}")
            status = 1
            continue
        for line in ctx.log:
            print("   " + line)
        by_src: dict[str, list[dict]] = {}
        for r in got:
            by_src.setdefault(r.get("source") or r["id"].split(":", 1)[0], []).append(r)
        for src, recs in by_src.items():
            path = RECORDS_DIR / f"{src}.jsonl"
            old = read_jsonl(path) if path.exists() else []
            if mod.MODE == "replace":
                merged = merge_collected(old, recs)
                added = sorted({r["id"] for r in recs} - {r["id"] for r in old})
            else:
                merged, added = _apply_update(old, recs, getattr(mod, "REFRESH_FIELDS", None))
            errs = [e for r in merged for e in validate_record(r)]
            print(f"   {src}: {len(recs)} collected, {len(added)} new, {len(errs)} validation problem(s)")
            for e in errs[:20]:
                print("     " + e)
            if errs:
                status = 1
                continue
            if not dry:
                write_jsonl(path, merged)
    return status
