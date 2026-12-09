#!/usr/bin/env python3
"""Estimate, then download, the code that dist/records.jsonl points to.

  python3 scripts/fetch_code.py estimate [--relevance core,boundary]
  python3 scripts/fetch_code.py download --dest /Volumes/X/organon-code [--full] [--jobs 4]

download is incremental: rerun it after the list or the upstream repos change.
New items are fetched; existing clones are fast-forwarded (reset) to the remote
default branch, keeping depth 1 unless --full (which also unshallows old clones);
AFP / Mizar / arXiv files are re-downloaded only when the server's ETag or
Last-Modified changed (recorded in <dest>/.organon-fetch.json). Items on disk that
the list no longer names are reported; --prune deletes them.

What gets fetched (one copy per repo / entry, deduplicated across records):
  github   every distinct `repo`; shallow clone of the default branch, plus every
           pinned `commit` fetched with depth 1 and tagged organon/<sha12>
           (--full: complete history instead). Repos in SPARSE_REPOS (very large
           multi-paper repos such as google-deepmind/formal-papers-<year>) are cloned
           blobless and sparse: only the `subdir`s the list names (plus top-level
           files) are checked out; the checkout set is refreshed on every run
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
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ROOT / "dist" / "records.jsonl"
UA = "organon-fetch-code/1.0"
# repos too large to check out whole: only the subdirs named by the records are fetched
SPARSE_REPOS = re.compile(r"^https://github\.com/google-deepmind/formal-papers(-[\w.-]+)?$")


# ---------------------------------------------------------------- targets
def load_targets(relevance: set[str]):
    gh: dict[str, set[str]] = defaultdict(set)          # repo url -> pinned commits
    sparse: dict[str, set[str]] = defaultdict(set)      # sparse repo url -> subdirs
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
            repo = repo.rstrip("/")
            gh[repo]
            if r.get("commit"):
                gh[repo].add(r["commit"])
            if SPARSE_REPOS.match(repo):
                sparse[repo].add((r.get("subdir") or "").strip("/"))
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
    # a record without subdir means "the whole repo": drop sparseness for that repo
    sparse = {k: v for k, v in sparse.items() if "" not in v}
    return gh, sparse, afp, mizar, zenodo, arxiv, skipped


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
    gh, sparse, afp, mizar, zen, arx, skipped = load_targets(args.relevance)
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
            note = err or f"{len(gh[repo])} pinned commit(s)"
            if repo in sparse and not err:
                note += f"; sparse, {len(sparse[repo])} subdir(s): whole-repo size, actual download far smaller"
            rows.append(("github", repo, size, note))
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
class Manifest:
    """<dest>/.organon-fetch.json: remote signature (ETag or Last-Modified+length) per download."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self.data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def get(self, key: str):
        with self.lock:
            return self.data.get(key)

    def set(self, key: str, value) -> None:
        with self.lock:
            self.data[key] = value
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=1, sort_keys=True), encoding="utf-8")
            tmp.replace(self.path)


def remote_sig(url: str) -> str | None:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            h = resp.headers
    except urllib.error.URLError:
        return None
    if h.get("ETag"):
        return h["ETag"]
    if h.get("Last-Modified"):
        return f"{h['Last-Modified']}|{h.get('Content-Length', '')}"
    return None


def fetch_file(url: str, out: Path, ctx) -> str:
    """Download url to out; when out exists, re-download only if the remote signature changed."""
    key = str(out.relative_to(ctx.root))
    if out.exists():
        if not ctx.update:
            return "exists"
        sig = remote_sig(url)
        if sig is None or sig == ctx.manifest.get(key):
            return "up to date"
        status = "updated"
    else:
        sig, status = remote_sig(url), "new"
    download(url, out)
    ctx.manifest.set(key, sig)
    return status


def git(*a, cwd=None):
    p = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-500:])
    return p.stdout.strip()


def fetch_github(repo: str, commits: set[str], ctx, subdirs: set[str] | None = None) -> str:
    """Clone, or bring an existing clone up to the remote default branch.

    Shallow clones stay shallow (depth 1) unless --full, which unshallows them; full
    clones are never made shallow. A clone with local edits is left alone.
    With subdirs: blobless clone with a cone-mode sparse checkout of just those dirs."""
    dest = ctx.root / "github" / repo.removeprefix("https://github.com/")
    url = repo + ".git"
    if (dest / ".git").exists():
        # left over from an interrupted run: stale locks, or a clone that never got a HEAD
        for lock in list((dest / ".git").glob("*.lock")) + list((dest / ".git" / "refs").rglob("*.lock")):
            lock.unlink()
        if subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"], cwd=dest,
                          capture_output=True).returncode != 0:
            shutil.rmtree(dest)
    if not (dest / ".git").exists():
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if subdirs:
            git("clone", "--quiet", "--filter=blob:none", "--no-checkout",
                *([] if ctx.full else ["--depth", "1"]), url, str(dest))
            git("sparse-checkout", "set", "--cone", *sorted(subdirs), cwd=dest)
            git("checkout", "--quiet", cwd=dest)
        else:
            git("clone", "--quiet", *([] if ctx.full else ["--depth", "1"]), url, str(dest))
        status = "new"
    elif not ctx.update:
        status = "exists"
        if subdirs:  # newly listed papers still get checked out
            git("sparse-checkout", "set", "--cone", *sorted(subdirs), cwd=dest)
    else:
        git("remote", "set-url", "origin", url, cwd=dest)
        if subdirs:
            git("sparse-checkout", "set", "--cone", *sorted(subdirs), cwd=dest)  # follows renames recorded in the list
        if git("status", "--porcelain", "--untracked-files=no", cwd=dest):
            return "skipped: local changes in working tree"
        shallow = git("rev-parse", "--is-shallow-repository", cwd=dest) == "true"
        depth = ["--unshallow"] if shallow and ctx.full else ["--depth", "1"] if shallow else []
        before = git("rev-parse", "HEAD", cwd=dest)
        git("fetch", "--quiet", *depth, "origin", "HEAD", cwd=dest)
        after = git("rev-parse", "FETCH_HEAD", cwd=dest)
        if before != after:
            git("reset", "--quiet", "--hard", "FETCH_HEAD", cwd=dest)
            status = f"updated {before[:7]}..{after[:7]}"
        else:
            status = "up to date" + (" (unshallowed)" if depth == ["--unshallow"] else "")
    shallow = git("rev-parse", "--is-shallow-repository", cwd=dest) == "true"
    missing = []
    for sha in sorted(commits):
        tag = f"organon/{sha[:12]}"
        if subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], cwd=dest,
                          capture_output=True).returncode == 0:
            continue
        if subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=dest,
                          capture_output=True).returncode != 0:
            try:
                git("fetch", "--quiet", *(["--depth", "1"] if shallow else []), "origin", sha, cwd=dest)
            except RuntimeError:
                missing.append(sha[:12])
                continue
        git("tag", "-f", tag, sha, cwd=dest)
    return status + (f" (missing commits: {','.join(missing)})" if missing else "")


def safe_extract(tgz: Path, into: Path) -> None:
    with tarfile.open(tgz) as t:
        if hasattr(tarfile, "data_filter"):
            t.extractall(into, filter="data")
        else:  # Python < 3.11.4: refuse absolute paths, .. and links
            for m in t.getmembers():
                if m.name.startswith("/") or ".." in Path(m.name).parts or m.issym() or m.islnk():
                    raise RuntimeError(f"unsafe tar member {m.name}")
            t.extractall(into)


def fetch_afp(entry: str, ctx) -> str:
    dest = ctx.root / "afp" / entry
    tgz = ctx.root / "afp" / ".tar" / f"{entry}.tar.gz"
    key = str(dest.relative_to(ctx.root))
    if dest.exists():
        if not ctx.update:
            return "exists"
        sig = remote_sig(afp_url(entry))
        if sig is None or sig == ctx.manifest.get(key):
            return "up to date"
        status = "updated"
    else:
        sig, status = remote_sig(afp_url(entry)), "new"
    download(afp_url(entry), tgz)
    xdir = ctx.root / "afp" / ".x" / entry
    if xdir.exists():
        shutil.rmtree(xdir)
    safe_extract(tgz, xdir)
    src = xdir / entry if (xdir / entry).is_dir() else xdir
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(str(src), dest)
    shutil.rmtree(xdir, ignore_errors=True)
    tgz.unlink()
    ctx.manifest.set(key, sig)
    return status


def fetch_zenodo(rid: str, wanted, ctx) -> str:
    """Zenodo record versions are immutable; a concept DOI resolving to a newer version
    lands in a new zenodo/<id>/ folder."""
    real_id, files, big = zenodo_files(rid, wanted, ctx.zenodo_max)
    ctx.expected.add(ctx.root / "zenodo" / real_id)
    new = 0
    for key, _, link in files:
        out = ctx.root / "zenodo" / real_id / key
        if not out.exists():
            download(link, out)
            new += 1
    skipped = f"; skipped over limit: {', '.join(k for k, _ in big)}" if big else ""
    return (f"new ({new} file(s))" if new else "up to date") + skipped


def run_download(args) -> int:
    root = Path(args.dest).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    gh, sparse, afp, mizar, zen, arx, skipped = load_targets(args.relevance)
    ctx = argparse.Namespace(root=root, full=args.full, update=not args.no_update,
                             zenodo_max=args.zenodo_max_gb * 2**30, expected=set(),
                             manifest=Manifest(root / ".organon-fetch.json"))
    jobs = []
    if "github" in args.only:
        jobs += [("github", r, lambda r=r: fetch_github(r, gh[r], ctx, sparse.get(r))) for r in sorted(gh)]
        ctx.expected |= {root / "github" / r.removeprefix("https://github.com/") for r in gh}
    if "afp" in args.only:
        jobs += [("afp", e, lambda e=e: fetch_afp(e, ctx)) for e in sorted(afp)]
        ctx.expected |= {root / "afp" / e for e in afp}
    if "mizar" in args.only:
        jobs += [("mizar", a, lambda a=a: fetch_file(mizar_url(a), root / "mizar" / f"{a}.miz", ctx))
                 for a in sorted(mizar)]
        ctx.expected |= {root / "mizar" / f"{a}.miz" for a in mizar}
    if "zenodo" in args.only:
        jobs += [("zenodo", z, lambda z=z: fetch_zenodo(z, zen[z], ctx)) for z in zen]
    if "arxiv" in args.only:
        jobs += [("arxiv", a, lambda a=a: fetch_file(f"https://arxiv.org/e-print/{a}",
                                                     root / "arxiv" / f"{a}.tar.gz", ctx)) for a in sorted(arx)]
        ctx.expected |= {root / "arxiv" / f"{a}.tar.gz" for a in arx}

    if args.match:
        pats = [m.lower() for m in args.match.split(",")]
        jobs = [j for j in jobs if any(m in j[1].lower() for m in pats)]
    log = (root / "fetch.log").open("a", encoding="utf-8")
    log.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(sys.argv[1:])}\n")
    counts: dict[str, int] = defaultdict(int)
    failed_kinds: set[str] = set()
    with cf.ThreadPoolExecutor(args.jobs) as ex:
        futs = {ex.submit(fn): (k, name) for k, name, fn in jobs}
        for i, fut in enumerate(cf.as_completed(futs), 1):
            k, name = futs[fut]
            try:
                msg = fut.result()
            except Exception as e:  # noqa: BLE001
                msg = f"FAILED: {e}"
                failed_kinds.add(k)
            counts["up to date" if msg.startswith("up to date") else msg.split()[0].rstrip(":")] += 1
            line = f"[{i}/{len(jobs)}] {k} {name}: {msg}"
            print(line, flush=True)
            log.write(line + "\n")

    # what is on disk but no longer in the list (removed, renamed, or filtered out)
    stale = []
    levels = {"github": 2, "afp": 1, "mizar": 1, "arxiv": 1, "zenodo": 1}
    for kind, depth in levels.items():
        if args.match or kind not in args.only or kind in failed_kinds or not (root / kind).is_dir():
            continue
        found = [p for p in (root / kind).glob("/".join(["*"] * depth)) if not p.name.startswith(".")]
        stale += sorted(p for p in found if p not in ctx.expected)
    if stale:
        print(f"\n{len(stale)} item(s) on disk no longer in the list"
              + (" — removing:" if args.prune else " (rerun with --prune to delete):"))
        for p in stale:
            print(f"  {p.relative_to(root)}")
            log.write(f"stale{' (removed)' if args.prune else ''}: {p.relative_to(root)}\n")
            if args.prune:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
                if p.parent != root / "github" and p.parent.parent == root / "github" and not any(p.parent.iterdir()):
                    p.parent.rmdir()
    log.close()
    summary = ", ".join(f"{n} {k}" for k, n in sorted(counts.items()))
    if args.match:
        # du over the whole destination takes minutes on a large external disk: only the matched items
        where = {"github": lambda n: root / "github" / n.removeprefix("https://github.com/"),
                 "afp": lambda n: root / "afp" / n, "mizar": lambda n: root / "mizar" / f"{n}.miz",
                 "arxiv": lambda n: root / "arxiv" / f"{n}.tar.gz", "zenodo": lambda n: root / "zenodo" / n}
        paths = [str(p) for k, n, _ in jobs if (p := where[k](n)).exists()]
        out = subprocess.run(["du", "-shc", *paths], capture_output=True, text=True).stdout if paths else ""
        print(f"\n{summary}; size of matched items: {out.splitlines()[-1].split()[0] if out else '0'}")
    else:
        print(f"\n{summary}; computing disk use of {root} (may take minutes; Ctrl-C is safe now) ...", flush=True)
        du = subprocess.run(["du", "-sh", str(root)], capture_output=True, text=True).stdout.split("\t")[0]
        print(f"disk use: {du}")
    return 1 if counts.get("FAILED") else 0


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
    d.add_argument("--match", help="only items whose repo URL / entry name contains one of these "
                   "comma-separated substrings (case-insensitive), e.g. EgoFakeFantasy,z2_eq_bm4")
    d.add_argument("--no-update", action="store_true",
                   help="only fetch what is missing; leave existing clones and files as they are")
    d.add_argument("--prune", action="store_true",
                   help="delete items on disk that are no longer in the list")
    args = ap.parse_args()
    args.relevance = set(args.relevance.split(","))
    if args.cmd == "download":
        args.only = set(args.only.split(","))
        return run_download(args)
    return estimate(args)


if __name__ == "__main__":
    sys.exit(main())
