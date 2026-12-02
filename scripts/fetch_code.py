#!/usr/bin/env python3
"""Estimate, then download, the code that dist/records.jsonl points to.

  python3 scripts/fetch_code.py estimate [--relevance core,boundary]
  python3 scripts/fetch_code.py download --dest /Volumes/X/organon-code [--full] [--jobs 4]

What gets fetched (one copy per repo / entry, deduplicated across records):
  github   every distinct `repo`; shallow clone of the default branch, plus every
           pinned `commit` fetched with depth 1 and tagged organon/<sha12>
           (--full: complete history instead)
  afp      per-entry release tarball isa-afp.org/release/afp-<entry>-current.tar.gz
  mizar    the referenced MML articles, mizar.uwb.edu.pl/version/current/mml/<art>.miz
           (MizarProject/mml is not a public GitHub repo)
  zenodo   files of the Zenodo record (only the named file when code_url names one);
           files over --zenodo-max-gb (default 1) are skipped and listed
  arxiv    e-print source tarball (contains the anc/ files)
Skipped (no download API / nothing to download): prove2.me, hexagonmath, other
platform pages, not-found, paper-only. The estimate lists their counts.

GitHub sizes come from the REST API (`size`, KB of the packed full-history repo).
Set GITHUB_TOKEN, or be logged in with `gh`, otherwise the 60 req/h anonymous
limit is not enough for ~320 repos.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ROOT / "dist" / "records.jsonl"
UA = "organon-fetch-code/1.0"


# ---------------------------------------------------------------- targets
def load_targets(relevance: set[str]):
    gh: dict[str, set[str]] = defaultdict(set)          # repo url -> pinned commits
    afp: set[str] = set()
    mizar: set[str] = set()
    zenodo: dict[str, set[str] | None] = {}             # record id -> file names (None = all)
    arxiv: set[str] = set()
    skipped: dict[str, int] = defaultdict(int)
    for line in RECORDS.open(encoding="utf-8"):
        r = json.loads(line)
        if r.get("relevance") not in relevance:
            continue
        host, kind = r.get("code_host"), r.get("artifact_kind")
        url = r.get("code_url") or ""
        repo = r.get("repo") or ""
        if host == "mizar.uwb.edu.pl" or repo == "https://github.com/MizarProject/mml":
            mizar.add(r["source_record_id"].lower())
        elif repo.startswith("https://github.com/"):
            gh[repo.rstrip("/")]
            if r.get("commit"):
                gh[repo.rstrip("/")].add(r["commit"])
        elif host == "isa-afp.org":
            m = re.search(r"/(?:entries|AFP)/([A-Za-z0-9_\-]+)", url)
            afp.add(m.group(1) if m else r["source_record_id"])
            m = re.match(r"AFP entr(?:y|ies) ([A-Za-z0-9_, \-]+)", r.get("artifact_note") or "")
            if m:
                afp.update(e.strip() for e in m.group(1).split(",") if e.strip())
        elif kind == "zenodo" or "zenodo" in url:
            m = re.search(r"zenodo\.org/records/(\d+)(?:/files/([^/?#]+))?", url) \
                or re.search(r"zenodo\.(\d+)()", url)
            if not m:
                skipped[f"zenodo-unparsed"] += 1
                continue
            rid, fname = m.group(1), m.group(2)
            if fname and zenodo.get(rid, set()) is not None:
                zenodo.setdefault(rid, set()).add(urllib.request.unquote(fname))
            else:
                zenodo[rid] = None
        elif kind == "arxiv-ancillary":
            m = re.search(r"arxiv\.org/src/([^/]+)/anc", url)
            if m:
                arxiv.add(m.group(1))
        else:
            skipped[f"{host or '-'} / {kind}"] += 1
    return gh, afp, mizar, zenodo, arxiv, skipped


def mizar_url(art: str) -> str:
    return f"https://mizar.uwb.edu.pl/version/current/mml/{art}.miz"


# ---------------------------------------------------------------- http
_TOKEN: str | None = None


def gh_token() -> str | None:
    global _TOKEN
    if _TOKEN is None:
        _TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
        if not _TOKEN and shutil.which("gh"):
            p = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
            _TOKEN = p.stdout.strip() if p.returncode == 0 else ""
    return _TOKEN or None


def http_json(url: str, github: bool = False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    if github and gh_token():
        req.add_header("Authorization", f"Bearer {gh_token()}")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def http_size(url: str) -> int | None:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            n = resp.headers.get("Content-Length")
            return int(n) if n else None
    except urllib.error.URLError:
        return None


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as f:
        shutil.copyfileobj(resp, f, 1 << 20)
    tmp.rename(dest)


def afp_url(entry: str) -> str:
    return f"https://www.isa-afp.org/release/afp-{entry}-current.tar.gz"


def zenodo_files(rid: str, wanted: set[str] | None, max_bytes: float = float("inf")):
    """-> (record id, [(name, size, url)] to fetch, [(name, size)] skipped as too big)"""
    data = http_json(f"https://zenodo.org/api/records/{rid}")
    out, big = [], []
    for f in data.get("files", []):
        key = f.get("key") or f.get("filename")
        if wanted is None or key in wanted:
            link = (f.get("links") or {}).get("self") or (f.get("links") or {}).get("content")
            if (f.get("size") or 0) > max_bytes:
                big.append((key, f.get("size")))
            else:
                out.append((key, f.get("size"), link))
    return str(data.get("id", rid)), out, big


# ---------------------------------------------------------------- estimate
def fmt(n: float | None) -> str:
    if n is None:
        return "?"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def estimate(args) -> int:
    gh, afp, mizar, zen, arx, skipped = load_targets(args.relevance)
    too_big: list[tuple[str, str, int]] = []
    if not gh_token():
        print("warning: no GitHub token (GITHUB_TOKEN or `gh auth login`); "
              "anonymous API allows 60 requests/hour", file=sys.stderr)

    def gh_size(repo):
        path = repo.removeprefix("https://github.com/")
        try:
            return repo, http_json(f"https://api.github.com/repos/{path}", github=True)["size"] * 1024, None
        except Exception as e:  # noqa: BLE001
            return repo, None, str(e)

    rows: list[tuple[str, str, int | None, str]] = []
    with cf.ThreadPoolExecutor(args.jobs) as ex:
        for repo, size, err in ex.map(gh_size, sorted(gh)):
            rows.append(("github", repo, size, err or f"{len(gh[repo])} pinned commit(s)"))
        for entry, size in zip(sorted(afp), ex.map(lambda e: http_size(afp_url(e)), sorted(afp))):
            rows.append(("afp", entry, size, "tar.gz (unpacked ≈ 3-5x)"))
        for art, size in zip(sorted(mizar), ex.map(lambda a: http_size(mizar_url(a)), sorted(mizar))):
            rows.append(("mizar", art, size, ".miz"))
        for rid, wanted in zen.items():
            try:
                _, files, big = zenodo_files(rid, wanted, args.zenodo_max_gb * 2**30)
                too_big += [(rid, k, n) for k, n in big]
                rows.append(("zenodo", rid, sum(f[1] or 0 for f in files),
                             f"{len(files)} file(s)" + (f", {len(big)} over limit skipped" if big else "")))
            except Exception as e:  # noqa: BLE001
                rows.append(("zenodo", rid, None, str(e)))
        for aid in sorted(arx):
            rows.append(("arxiv", aid, http_size(f"https://arxiv.org/e-print/{aid}"), "e-print"))

    by_kind: dict[str, list] = defaultdict(list)
    for r in rows:
        by_kind[r[0]].append(r)
    print(f"\nrelevance: {','.join(sorted(args.relevance))}\n")
    print(f"{'kind':8} {'items':>6} {'known size':>12} {'unknown':>8}")
    total = 0
    for kind, rs in by_kind.items():
        known = sum(r[2] for r in rs if r[2] is not None)
        total += known
        print(f"{kind:8} {len(rs):6} {fmt(known):>12} {sum(r[2] is None for r in rs):8}")
    print(f"{'total':8} {len(rows):6} {fmt(total):>12}")
    print("\n(github = packed full-history size from the API; a shallow clone is usually "
          "smaller in .git but adds an uncompressed working tree)\n")
    print("largest 25:")
    for k, name, size, note in sorted(rows, key=lambda r: -(r[2] or 0))[:25]:
        print(f"  {fmt(size):>10}  {k:7} {name}  ({note})")
    errs = [r for r in rows if r[2] is None]
    if errs:
        print(f"\nno size for {len(errs)}:")
        for k, name, _, note in errs[:40]:
            print(f"  {k:7} {name}  {note}")
    if too_big:
        print(f"\nzenodo files over {args.zenodo_max_gb} GB, skipped (raise --zenodo-max-gb to include):")
        for rid, k, n in too_big:
            print(f"  {fmt(n):>10}  {rid}/{k}")
        print(f"  {fmt(sum(n for *_, n in too_big)):>10}  total skipped")
    if skipped:
        print("\nnot downloadable (records):")
        for k, n in sorted(skipped.items(), key=lambda x: -x[1]):
            print(f"  {n:5}  {k}")
    if args.csv:
        with open(args.csv, "w", encoding="utf-8") as f:
            f.write("kind,name,bytes,note\n")
            for k, name, size, note in rows:
                f.write(f'{k},{name},{size if size is not None else ""},"{note}"\n')
        print(f"\nwrote {args.csv}")
    return 0


# ---------------------------------------------------------------- download
def git(*a, cwd=None):
    p = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-500:])
    return p.stdout


def fetch_github(repo: str, commits: set[str], root: Path, full: bool) -> str:
    path = repo.removeprefix("https://github.com/")
    dest = root / "github" / path
    if not (dest / ".git").exists():
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        depth = [] if full else ["--depth", "1"]
        git("clone", "--quiet", *depth, repo + ".git", str(dest))
    missing = []
    for sha in sorted(commits):
        if subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=dest,
                          capture_output=True).returncode == 0:
            git("tag", "-f", f"organon/{sha[:12]}", sha, cwd=dest)
            continue
        try:
            git("fetch", "--quiet", *([] if full else ["--depth", "1"]), "origin", sha, cwd=dest)
            git("tag", "-f", f"organon/{sha[:12]}", sha, cwd=dest)
        except RuntimeError:
            missing.append(sha[:12])
    return f"ok{' (missing commits: ' + ','.join(missing) + ')' if missing else ''}"


def fetch_afp(entry: str, root: Path) -> str:
    dest = root / "afp" / entry
    if dest.exists():
        return "exists"
    tgz = root / "afp" / ".tar" / f"{entry}.tar.gz"
    if not tgz.exists():
        download(afp_url(entry), tgz)
    xdir = root / "afp" / ".x"
    with tarfile.open(tgz) as t:
        if hasattr(tarfile, "data_filter"):
            t.extractall(xdir, filter="data")
        else:  # Python < 3.11.4: refuse absolute paths, .. and links
            for m in t.getmembers():
                if m.name.startswith("/") or ".." in Path(m.name).parts or m.issym() or m.islnk():
                    raise RuntimeError(f"unsafe tar member {m.name}")
            t.extractall(xdir)
    src = root / "afp" / ".x" / entry
    if not src.exists():  # tarball layout differs: keep whatever it unpacked
        src = root / "afp" / ".x"
    shutil.move(str(src), dest)
    tgz.unlink()
    return "ok"


def fetch_zenodo(rid: str, wanted, root: Path, max_bytes: float) -> str:
    real_id, files, big = zenodo_files(rid, wanted, max_bytes)
    for key, _, link in files:
        out = root / "zenodo" / real_id / key
        if not out.exists():
            download(link, out)
    skipped = f"; skipped over limit: {', '.join(k for k, _ in big)}" if big else ""
    return f"ok ({len(files)} file(s){skipped})"


def fetch_mizar(art: str, root: Path) -> str:
    out = root / "mizar" / f"{art}.miz"
    if not out.exists():
        download(mizar_url(art), out)
    return "ok"


def fetch_arxiv(aid: str, root: Path) -> str:
    out = root / "arxiv" / f"{aid}.tar.gz"
    if not out.exists():
        download(f"https://arxiv.org/e-print/{aid}", out)
    return "ok"


def run_download(args) -> int:
    root = Path(args.dest).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    gh, afp, mizar, zen, arx, skipped = load_targets(args.relevance)
    jobs = []
    if "github" in args.only:
        jobs += [("github", r, lambda r=r: fetch_github(r, gh[r], root, args.full)) for r in sorted(gh)]
    if "afp" in args.only:
        jobs += [("afp", e, lambda e=e: fetch_afp(e, root)) for e in sorted(afp)]
    if "mizar" in args.only:
        jobs += [("mizar", a, lambda a=a: fetch_mizar(a, root)) for a in sorted(mizar)]
    if "zenodo" in args.only:
        lim = args.zenodo_max_gb * 2**30
        jobs += [("zenodo", z, lambda z=z: fetch_zenodo(z, zen[z], root, lim)) for z in zen]
    if "arxiv" in args.only:
        jobs += [("arxiv", a, lambda a=a: fetch_arxiv(a, root)) for a in sorted(arx)]
    log = (root / "fetch.log").open("a", encoding="utf-8")
    fails = 0
    with cf.ThreadPoolExecutor(args.jobs) as ex:
        futs = {ex.submit(fn): (k, name) for k, name, fn in jobs}
        for i, fut in enumerate(cf.as_completed(futs), 1):
            k, name = futs[fut]
            try:
                msg = fut.result()
            except Exception as e:  # noqa: BLE001
                msg, fails = f"FAILED: {e}", fails + 1
            line = f"[{i}/{len(jobs)}] {k} {name}: {msg}"
            print(line, flush=True)
            log.write(line + "\n")
    du = subprocess.run(["du", "-sh", str(root)], capture_output=True, text=True).stdout.strip()
    print(f"\n{len(jobs) - fails} ok, {fails} failed; disk use: {du}")
    return 1 if fails else 0


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("estimate", "download"):
        p = sub.add_parser(name)
        p.add_argument("--relevance", default="core,boundary",
                       help="comma list of core,boundary,unscreened,excluded (default core,boundary)")
        p.add_argument("--jobs", type=int, default=8 if name == "estimate" else 4)
        p.add_argument("--zenodo-max-gb", type=float, default=1.0,
                       help="skip Zenodo files larger than this (default 1 GB)")
    sub.choices["estimate"].add_argument("--csv", help="also write per-item sizes to this CSV")
    d = sub.choices["download"]
    d.add_argument("--dest", required=True)
    d.add_argument("--full", action="store_true", help="full git history instead of depth 1")
    d.add_argument("--only", default="github,afp,mizar,zenodo,arxiv")
    args = ap.parse_args()
    args.relevance = set(args.relevance.split(","))
    if args.cmd == "download":
        args.only = set(args.only.split(","))
        return run_download(args)
    return estimate(args)


if __name__ == "__main__":
    sys.exit(main())
