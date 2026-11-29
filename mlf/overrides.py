"""Apply hand-curated overrides (data/overrides/*.yaml) to records.

File format:
    description: why / how the overrides were made
    date: YYYY-MM-DD
    set:
      <record id>: {field: value, ...}
    merge_works:            # optional: groups of record ids that are the same result
      - [id1, id2]
    split_works:            # optional: ids that must NOT be merged with anything
      - id3

Every field set this way is added to the record's `manual_fields`, so collectors
will not overwrite it on the next run.
"""
from __future__ import annotations

from collections import defaultdict

import yaml

from .core import DATA_DIR, read_jsonl, record_files, write_jsonl

OVERRIDES_DIR = DATA_DIR / "overrides"


def load_overrides() -> list[dict]:
    out = []
    for p in sorted(OVERRIDES_DIR.glob("*.yaml")):
        doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        doc["_file"] = p.name
        out.append(doc)
    return out


def apply_overrides() -> int:
    sets: dict[str, dict] = {}
    for doc in load_overrides():
        for rid, fields in (doc.get("set") or {}).items():
            sets.setdefault(rid, {}).update(fields)
    touched = 0
    missing = set(sets)
    for path in record_files():
        recs = read_jsonl(path)
        changed = False
        for r in recs:
            if r["id"] in sets:
                missing.discard(r["id"])
                for k, v in sets[r["id"]].items():
                    if r.get(k) != v:
                        r[k] = v
                        changed = True
                mf = list(dict.fromkeys(r.get("manual_fields", []) + list(sets[r["id"]])))
                if mf != r.get("manual_fields"):
                    r["manual_fields"] = mf
                    changed = True
                touched += 1
        if changed:
            write_jsonl(path, recs)
    for rid in sorted(missing):
        print(f"warning: override for unknown record {rid}")
    return touched


def work_constraints() -> tuple[list[list[str]], set[str]]:
    merges, splits = [], set()
    for doc in load_overrides():
        merges.extend(doc.get("merge_works") or [])
        splits.update(doc.get("split_works") or [])
    return merges, splits
