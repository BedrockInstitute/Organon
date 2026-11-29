"""Command line: python -m mlf <command>

  validate [file...]  check data/records/*.jsonl (or the given files) against schema/
  works               recompute work_id (dedup across sources) and data/works.jsonl
  build               write dist/ (CSV, JSONL, stats) from data/
  collect <src>...    run collectors (needs network); `collect --list` shows them
  apply-overrides     apply data/overrides/*.yaml to records (locks those fields)
  migrate-legacy      re-create data/records from legacy/*.v1.csv (destructive)
  docs                regenerate docs/columns.md from schema/fields.yaml
"""
from __future__ import annotations

import sys


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    if cmd == "validate":
        from pathlib import Path
        from .core import validate_all
        errs = validate_all([Path(a) for a in args] or None)
        for e in errs:
            print(e)
        print(f"{len(errs)} problem(s)")
        return 1 if errs else 0
    if cmd == "works":
        from .works import assign_works
        n = assign_works()
        print(f"{n} works")
        return 0
    if cmd == "build":
        from .build import build
        build()
        return 0
    if cmd == "docs":
        from .build import write_columns_doc
        write_columns_doc()
        return 0
    if cmd == "collect":
        from .collectors import run
        return run(args)
    if cmd == "apply-overrides":
        from .overrides import apply_overrides
        print(f"{apply_overrides()} record(s) touched")
        return 0
    if cmd == "migrate-legacy":
        from .migrate_legacy import migrate
        res = migrate()
        for k, v in sorted(res.items()):
            print(f"{k}: {len(v)}")
        return 0
    print(f"unknown command {cmd!r}\n{__doc__}")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
