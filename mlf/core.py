"""Schema loading, record IO and validation."""
from __future__ import annotations

import datetime as _dt
import json
import re
from pathlib import Path
from typing import Iterable, Iterator

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = ROOT / "schema"
DATA_DIR = ROOT / "data"
RECORDS_DIR = DATA_DIR / "records"
DIST_DIR = ROOT / "dist"

_FIELDS = None
_VOCAB = None
_SOURCES = None


def fields() -> list[dict]:
    global _FIELDS
    if _FIELDS is None:
        _FIELDS = yaml.safe_load((SCHEMA_DIR / "fields.yaml").read_text(encoding="utf-8"))
    return _FIELDS


def field_keys() -> list[str]:
    return [f["key"] for f in fields()]


def vocab() -> dict[str, dict[str, str]]:
    global _VOCAB
    if _VOCAB is None:
        _VOCAB = yaml.safe_load((SCHEMA_DIR / "vocab.yaml").read_text(encoding="utf-8"))
    return _VOCAB


def sources() -> dict[str, dict]:
    global _SOURCES
    if _SOURCES is None:
        raw = yaml.safe_load((DATA_DIR / "sources.yaml").read_text(encoding="utf-8"))
        _SOURCES = {s["slug"]: s for s in raw["sources"]}
    return _SOURCES


# ---------------------------------------------------------------- IO

def record_files() -> list[Path]:
    return sorted(RECORDS_DIR.glob("*.jsonl"))


def read_jsonl(path) -> list[dict]:
    path = Path(path)
    out = []
    with path.open(encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:  # pragma: no cover
                raise SystemExit(f"{path}:{n}: invalid JSON: {e}")
    return out


def normalize(rec: dict) -> dict:
    """Drop empty values and order keys as in fields.yaml (unknown keys last)."""
    order = field_keys()
    def empty(v):
        return v is None or v == "" or v == [] or v == {}
    out = {k: rec[k] for k in order if k in rec and not empty(rec[k])}
    for k in rec:
        if k not in out and k not in order and not empty(rec[k]):
            out[k] = rec[k]
    return out


def write_jsonl(path, records: Iterable[dict]) -> None:
    path = Path(path)
    recs = sorted((normalize(r) for r in records), key=lambda r: r["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n")


def all_records() -> list[dict]:
    recs = []
    for p in record_files():
        recs.extend(read_jsonl(p))
    return recs


# ---------------------------------------------------------------- validation

_URL = re.compile(r"^https?://\S+$")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ID = re.compile(r"^[a-z0-9][a-z0-9-]*:\S.*$")


def validate_record(rec: dict, where: str = "") -> list[str]:
    errs: list[str] = []
    voc = vocab()
    known = set(field_keys())
    p = f"{where}{rec.get('id', '?')}: "
    for f in fields():
        k, t = f["key"], f["type"]
        v = rec.get(k)
        if v in (None, "", [], {}):
            if f.get("required"):
                errs.append(p + f"missing required field {k}")
            continue
        if t in ("str", "url", "date") and not isinstance(v, str):
            errs.append(p + f"{k} should be a string"); continue
        if t == "int" and not (isinstance(v, int) and not isinstance(v, bool)):
            errs.append(p + f"{k} should be an integer"); continue
        if t == "bool" and not isinstance(v, bool):
            errs.append(p + f"{k} should be true/false"); continue
        if t == "dict" and not isinstance(v, dict):
            errs.append(p + f"{k} should be an object"); continue
        if t.startswith("list") and not isinstance(v, list):
            errs.append(p + f"{k} should be a list"); continue
        if t == "url" and not _URL.match(v):
            errs.append(p + f"{k} is not a URL: {v!r}")
        if t == "list[url]":
            for x in v:
                if not isinstance(x, str) or not _URL.match(x):
                    errs.append(p + f"{k} contains a non-URL: {x!r}")
        if t == "list[str]":
            for x in v:
                if not isinstance(x, str) or not x.strip():
                    errs.append(p + f"{k} contains an empty/non-string item")
        if t == "list[ref]":
            for x in v:
                if not isinstance(x, dict) or not (x.get("title") or x.get("raw")):
                    errs.append(p + f"{k}: each reference needs title or raw")
        if t == "date" and not _DATE.match(v):
            errs.append(p + f"{k} should be YYYY-MM-DD")
        if "vocab" in f:
            table = voc[f["vocab"]]
            vals = v if isinstance(v, list) else [v]
            for x in vals:
                if x not in table:
                    errs.append(p + f"{k}: {x!r} not in vocab.{f['vocab']}")
    if rec.get("commit") and not _SHA.match(rec["commit"]):
        errs.append(p + "commit should be a 40-char lowercase hex SHA")
    if "id" in rec and not _ID.match(rec["id"]):
        errs.append(p + "id should look like `<source>:<local-id>`")
    if "id" in rec and "source" in rec and not rec["id"].startswith(rec["source"] + ":"):
        errs.append(p + "id prefix must equal source")
    if rec.get("source") and rec["source"] not in sources():
        errs.append(p + f"unknown source {rec['source']!r} (add it to data/sources.yaml)")
    if isinstance(rec.get("file_counts"), dict):
        for a, n in rec["file_counts"].items():
            if a not in voc["assistants"] or not isinstance(n, int):
                errs.append(p + f"file_counts entry {a!r}: {n!r} invalid")
    for k in rec.get("manual_fields", []):
        if k not in known:
            errs.append(p + f"manual_fields names unknown field {k!r}")
    for k in rec:
        if k not in known:
            errs.append(p + f"unknown field {k!r}")
    return errs


def validate_all(paths: list[Path] | None = None) -> list[str]:
    errs: list[str] = []
    seen: dict[str, str] = {}
    files = paths or record_files()
    for path in files:
        for rec in read_jsonl(path):
            errs.extend(validate_record(rec, f"{path.name}: "))
            rid = rec.get("id")
            if rid in seen:
                errs.append(f"{path.name}: duplicate id {rid} (also in {seen[rid]})")
            seen[rid] = path.name
            if rec.get("source") and path.stem != rec["source"] and not path.stem.startswith(rec["source"] + "."):
                errs.append(f"{path.name}: {rid} has source {rec['source']} but lives in {path.name}")
    env_path = DATA_DIR / "build_envs.jsonl"
    if env_path.exists():
        envs = {e["key"] for e in read_jsonl(env_path)}
        for path in files:
            for rec in read_jsonl(path):
                if rec.get("build_env") and rec["build_env"] not in envs:
                    errs.append(f"{path.name}: {rec['id']} build_env {rec['build_env']} missing from build_envs.jsonl")
    return errs


def today() -> str:
    return _dt.date.today().isoformat()


def merge_collected(old: list[dict], new: list[dict], drop_missing: bool = False) -> list[dict]:
    """Merge freshly collected records into an existing file.

    * fields listed in an old record's `manual_fields` are kept;
    * `work_id` is kept (it is recomputed by `mlf works` anyway);
    * records that disappeared upstream are kept (with a note) unless drop_missing.
    """
    old_by = {r["id"]: r for r in old}
    out = []
    for r in new:
        prev = old_by.pop(r["id"], None)
        if prev:
            for k in prev.get("manual_fields", []):
                if k in prev:
                    r[k] = prev[k]
            if prev.get("manual_fields"):
                r["manual_fields"] = prev["manual_fields"]
            if prev.get("work_id") and not r.get("work_id"):
                r["work_id"] = prev["work_id"]
        out.append(r)
    if not drop_missing:
        for r in old_by.values():
            note = r.get("notes", "")
            tag = "上游本次采集未返回此条"
            if tag not in note:
                r["notes"] = (note + "；" if note else "") + tag
            out.append(r)
    return out
