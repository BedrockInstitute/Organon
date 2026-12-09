"""DeepMind formal-papers: logic papers from the site catalog, classified via arXiv categories.

Site catalog: google-deepmind.github.io/formal-papers/data/catalog/opensource.json (every
released paper: slug, arxiv_id, repo_name, repo_subdir, title, authors, primary_category,
loc, lean_files, theorem_count, axiom_tier, errata, license). The catalog only has the
primary category, so arXiv categories (cross-lists) come from export.arxiv.org and are
cached in data/cache/deepmind-formal-papers-arxiv.jsonl: each run queries arXiv only
for catalog ids not yet in the cache.

Selection (same rules as the initial import of 2026-12-07):
  core       arXiv classes contain math.LO with primary math.LO or cs.LO, or a
             set-theory title
  boundary   math.LO cross-list with another primary; cs.LO-only with logic keywords
  unscreened cs.LO-only without logic keywords
Hand-picked papers from other classes are kept as they are (never re-derived).
Existing records only get the catalog statistics refreshed (REFRESH_FIELDS); papers
that left the catalog get platform_status "removed-from-catalog".
The PaperLib area records (PaperLib/<Area>) get their size_note refreshed.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from ..core import DATA_DIR, RECORDS_DIR, read_jsonl

SOURCES = ["deepmind-formal-papers"]
MODE = "update"
REFRESH_FIELDS = {"size_note", "file_counts", "permitted_axioms", "notes", "license", "lean_toolchain",
                  "platform_status", "snapshot_date"}

SRC = "deepmind-formal-papers"
SITE = "https://google-deepmind.github.io/formal-papers/data/"
ARXIV_API = "https://export.arxiv.org/api/query"
CACHE = DATA_DIR / "cache" / f"{SRC}-arxiv.jsonl"
LIB_COMMIT = "91adefe6461210c45db016e24d90cbff62062886"  # build_envs.jsonl key; bump both together
BUILD_ENV = f"google-deepmind/formal-papers@{LIB_COMMIT}"
STD3 = ["propext", "Classical.choice", "Quot.sound"]
AI_NOTE = "formalization.yaml：automation method autonomous，模型 Gemini 4；README：全部由 AI 系统自主生成"
REVIEW = "agent-reviewed（仅 AI 代理审查；author_endorsement: not-contacted）"
NS = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
MAX_IDS_PER_RUN = 3000     # the rest waits for next week's run (arXiv rate-limits shared CI IPs)
PAUSE = 5                  # seconds between arXiv requests

SUB_RULES = [(k, re.compile(p, re.I)) for k, p in [
    ("set-theory", r"large cardinal|forcing|\bZFC?\b|ultrafilter|inaccessible|measurable cardinal|supercompact|Woodin|"
     r"stationary (?:set|subset)|\bclub\b|\bpcf\b|determinacy|inner model|Aronszajn|Suslin|continuum hypothesis|"
     r"Martin'?s axiom|ultrapower|cardinal characteristic|cardinal invariant|set theory|set-theoretic|axiom of choice|"
     r"descriptive set|Borel (?:equivalence|reduc|set|function|graph|chromatic|combinatorics)|Polish (?:space|group)|"
     r"projective|\\aleph|\\omega_1|\\kappa|partition relation|P-point|tree property|cofinal|almost disjoint|"
     r"\bcardinals?\b|\bordinals?\b|well-?order|Ramsey|ideal on|ideals on|\bCH\b|choiceless|\bZF\b|NBG|Morse"),
    ("model-theory", r"model theor|o-minimal|stable theor|stability|\bNIP\b|quantifier elimination|elementary (?:equivalen|extension|class)|"
     r"saturated|types? over|Fra[iï]ss[eé]|ultraproduct|categoricity|definable|theory of|model companion|existentially closed|"
     r"first-order theor|decidable theor|Vaught|Morley|nonstandard model|valued field|abstract elementary"),
    ("computability", r"computab|recursive|recursion theor|Turing degree|degrees? of|Weihrauch|c\.e\.|r\.e\.|"
     r"Kolmogorov|algorithmic random|Martin-L[oö]f random|undecidab|Halting|hyperarithmetic|\\Pi\^0|\\Sigma\^0|"
     r"Turing machine|enumeration degree|reverse math"),
    ("proof-theory", r"proof theor|ordinal analysis|cut[- ]elimination|sequent|consistency|Peano arithmetic|\bPA\b|"
     r"bounded arithmetic|reverse math|incompleteness|G[oö]del|provab|conservative extension|realizab|Heyting arithmetic|"
     r"second-order arithmetic|\bRCA|\bACA|\bWKL|natural deduction|proof system|proof complexity|consistency (?:of|strength|proof)"),
    ("nonclassical-logic", r"modal|temporal logic|intuitionistic|substructural|linear logic|many-valued|fuzzy|"
     r"paraconsistent|relevan(?:t|ce) logic|epistemic|deontic|provability logic|team semantics|dependence logic|"
     r"description logic|non-classical|nonclassical|intermediate logic|bi-intuitionistic|Kripke"),
    ("algebraic-logic", r"Boolean algebra|Heyting algebra|MV-algebra|residuated|lattice|variet(?:y|ies)|quasivariet|"
     r"equational|universal algebra|clone|algebraic logic|relation algebra|cylindric|Stone duality"),
    ("type-theory", r"type theor|dependent type|homotopy type|univalen|\bHoTT\b|cubical|inductive type|"
     r"Martin-L[oö]f type|calculus of constructions|proof assistant"),
    ("lambda-calculus", r"lambda[- ]calcul|\\lambda-calcul|combinatory logic|\bPCF\b|beta[- ]reduction"),
    ("categorical-logic", r"topos|categorical logic|categorical semantics|hyperdoctrine|fibration|monad|coalgebra"),
    ("rewriting", r"rewriting|termination|confluen"),
    ("complexity", r"complexity|NP-|PSPACE|EXPTIME|descriptive complexity|polynomial[- ]time|circuit"),
    ("semantics", r"semantics|bisimul|process calcul|program logic|Hoare|separation logic|denotational|game semantics"),
    ("constructive-math", r"constructive|Bishop|choice sequence|intuitionistic mathematics|univalent foundations"),
    ("nonstandard-analysis", r"nonstandard analysis|hyperreal|infinitesimal"),
    ("general-logic", r"MSO|monadic second-order|decidab|Skolem|Herbrand|first-order logic|propositional|completeness theorem|"
     r"compactness|satisfiab|\bSAT\b|Craig|Beth|Lindstr[oö]m|abstract logic|infinitary logic|second-order logic|higher-order logic"),
]]
SET_THEORY = SUB_RULES[0][1]
LOGIC_KW = re.compile("|".join(p.pattern for k, p in SUB_RULES if k not in ("complexity", "semantics", "rewriting")), re.I)


def subfields(text: str) -> list[str]:
    return [k for k, p in SUB_RULES if p.search(text)][:4] or ["general-logic"]


def classify(p: dict, meta: dict, text: str) -> tuple[str, str] | None:
    """(relevance, basis) for a catalog paper, or None if it is not a logic paper."""
    prim_cat = p["primary_category"]
    prim_ax = meta.get("primary") or prim_cat
    allc = set(meta.get("cats") or []) | {prim_cat}
    if "math.LO" in allc:
        if "math.LO" in (prim_cat, prim_ax) or prim_ax == "cs.LO":
            return "core", f"arXiv 分类：主分类 {prim_ax}，含 math.LO"
        if SET_THEORY.search(p["title"]):
            return "core", f"arXiv 交叉列入 math.LO（主分类 {prim_ax}），标题为集合论"
        return "boundary", f"arXiv 交叉列入 math.LO（主分类 {prim_ax}）"
    if "cs.LO" in allc:
        if LOGIC_KW.search(text):
            return "boundary", f"arXiv 分类 cs.LO（主分类 {prim_ax}），标题/摘要含逻辑关键词"
        return "unscreened", f"arXiv 分类 cs.LO（主分类 {prim_ax}），未见数理逻辑关键词，待人工筛选"
    return None


def stats(p: dict, toolchain: str) -> dict:
    """The fields that follow the catalog (refreshed on existing records)."""
    tier = p["axiom_tier"]
    r = {
        "size_note": f"{p['lean_files']} 个 .lean 文件，{p['loc']} 行，{p['theorem_count']} 个定理",
        "file_counts": {"lean4": p["lean_files"]},
        "license": p["license_name"], "lean_toolchain": toolchain, "platform_status": "released",
        "notes": f"站点目录字段：axiom_tier={tier}，is_disproof={p['is_disproof']}，has_errata={p['has_errata']}，"
                 f"errata_count={p['errata_count']}，megatheorem_count={p['megatheorem_count']}（含义以站点说明为准，未逐篇核对）",
    }
    if tier == "standard":
        r["permitted_axioms"] = STD3
    elif tier.startswith("megatheorem"):
        r["permitted_axioms"] = STD3 + ["PaperLib megatheorem 私有公理"]
    return r


def paper_record(p: dict, meta: dict, rel: str, basis: str, toolchain: str, snapshot: str) -> dict:
    aid = p["arxiv_id"]
    sub = p["repo_subdir"].strip("/")
    title = p["title"] if p.get("title") and p["title"].strip() != aid else (meta.get("title") or aid)
    tree = f"https://github.com/google-deepmind/{p['repo_name']}/tree/main/{sub}"
    cats = meta.get("cats") or [p["primary_category"]]
    r = {
        "id": f"{SRC}:{p['slug']}", "source": SRC, "source_record_id": p["slug"], "record_url": tree,
        "relevance": rel, "relevance_basis": basis, "subfields": subfields(f"{p['title']} {meta.get('abstract', '')}"),
        "subfield_note": "按标题与摘要关键词自动归类，未人工核对",
        "title": re.sub(r"\s+", " ", title).strip(),
        "authors": [a.strip() for a in re.split(r",\s*|\s+and\s+", p.get("authors") or "") if a.strip()],
        "summary": (meta.get("abstract") or "")[:800], "year": p["year"],
        "arxiv_classes": list(dict.fromkeys([meta.get("primary") or p["primary_category"]] + cats)),
        "assistants": ["lean4"], "assistant_evidence": "files", "artifact_kind": "repo-subdir",
        "artifact_note": "DeepMind formal-papers 年份仓库中的一篇论文（独立 Lake 包）",
        "code_host": "github.com", "repo": f"https://github.com/google-deepmind/{p['repo_name']}", "ref": "main",
        "subdir": sub, "code_url": tree,
        "sorry_count": 0, "sorry_note": "构建规则：sorry 视为错误；formalization.yaml 记录 sorry_count",
        "build_env": BUILD_ENV,
        "references": [{"kind": "paper", "role": "被形式化的论文", "title": title, "url": f"https://arxiv.org/abs/{aid}",
                        **({"venue": meta["journal_ref"]} if meta.get("journal_ref") else {})}],
        "related_papers": [f"https://arxiv.org/abs/{aid}"] + ([f"https://doi.org/{meta['doi']}"] if meta.get("doi") else []),
        "original_result": False, "ai_involvement": "ai-generated", "ai_note": AI_NOTE, "review_status": REVIEW,
        "snapshot_date": snapshot,
    }
    r.update(stats(p, toolchain))
    return r


def parse_arxiv(xml: bytes) -> dict[str, dict]:
    out = {}
    for e in ET.fromstring(xml).findall("a:entry", NS):
        m = re.search(r"/abs/(.+?)(?:v\d+)?$", e.findtext("a:id", "", NS))
        if not m:
            continue
        pc = e.find("x:primary_category", NS)
        out[m.group(1)] = {
            "id": m.group(1), "primary": pc.get("term") if pc is not None else None,
            "title": " ".join((e.findtext("a:title", "", NS) or "").split()),
            "cats": [c.get("term") for c in e.findall("a:category", NS)],
            "abstract": " ".join((e.findtext("a:summary", "", NS) or "").split()),
            "doi": (e.findtext("x:doi", "", NS) or "").strip(),
            "journal_ref": (e.findtext("x:journal_ref", "", NS) or "").strip(),
        }
    return out


def load_cache(path: Path = CACHE) -> dict[str, dict]:
    return {x["id"]: x for x in read_jsonl(path)} if path.exists() else {}


def save_cache(cache: dict[str, dict], path: Path = CACHE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for k in sorted(cache):
            x = cache[k]
            f.write(json.dumps({"id": k, "primary": x.get("primary"), "cats": x.get("cats", [])},
                               ensure_ascii=False) + "\n")


def arxiv_links() -> dict[str, list[str]]:
    """arXiv id -> ids of records in other sources that cite it."""
    out: dict[str, list[str]] = {}
    pat = re.compile(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5}|[a-z\-]+/\d{7})")
    for f in RECORDS_DIR.glob("*.jsonl"):
        if f.stem == SRC:
            continue
        for x in read_jsonl(f):
            texts = [x.get("record_url", "")] + x.get("related_papers", []) + \
                [y.get("url", "") for y in x.get("references", []) if isinstance(y, dict)]
            for t in texts:
                for m in pat.finditer(t or ""):
                    out.setdefault(m.group(1), []).append(x["id"])
    return out


def arxiv_query(ctx, ids: list[str]) -> bytes | None:
    """One id_list request; backs off on HTTP 429/503 and gives up (None) after ~5 minutes."""
    url = ARXIV_API + "?" + urllib.parse.urlencode({"id_list": ",".join(ids), "max_results": len(ids)})
    for wait in (0, 30, 60, 90, 120):
        time.sleep(wait)
        try:
            return ctx.get(url, retries=1)
        except Exception as e:  # noqa: BLE001  (ctx.get wraps urllib errors in RuntimeError)
            if not re.search(r"HTTP Error (429|503)", str(e)):
                raise
    return None


def collect(ctx) -> list[dict]:
    manifest = ctx.get_json(SITE + "manifest.json")
    toolchain = manifest.get("toolchain") or "leanprover/lean4:v4.36.0"
    catalog = [p for p in ctx.get_json(SITE + "catalog/opensource.json") if p.get("slug", "").startswith("arxiv-")]
    ctx.log.append(f"catalog built {manifest.get('built_at')}: {len(catalog)} arXiv papers, toolchain {toolchain}")
    path = RECORDS_DIR / f"{SRC}.jsonl"
    existing = {r["id"]: r for r in read_jsonl(path)} if path.exists() else {}

    cache = load_cache()
    missing = sorted({p["arxiv_id"] for p in catalog} - set(cache))
    todo = missing[:MAX_IDS_PER_RUN]
    fresh: dict[str, dict] = {}
    asked = 0
    for i in range(0, len(todo), 100):
        batch = todo[i:i + 100]
        raw = arxiv_query(ctx, batch)
        if raw is None:
            ctx.log.append(f"arXiv kept refusing (rate limit); stopped after {asked} id(s), the rest waits for the next run")
            break
        got = parse_arxiv(raw)
        fresh.update(got)
        for k in batch:  # ids arXiv does not return are cached too, so they are not re-asked
            cache[k] = got.get(k, {"primary": None, "cats": []})
        asked += len(batch)
        time.sleep(PAUSE)
    ctx.log.append(f"arXiv: {asked} of {len(missing)} new id(s) queried, {len(fresh)} returned")
    if not ctx.dry_run:
        save_cache(cache)

    links = arxiv_links()
    out, seen, new = [], set(), 0
    for p in catalog:
        rid = f"{SRC}:{p['slug']}"
        seen.add(rid)
        if rid in existing:
            out.append({"id": rid, **stats(p, toolchain), "snapshot_date": ctx.snapshot})
            continue
        aid = p["arxiv_id"]
        if aid not in fresh:  # cached earlier and not selected then: categories don't change
            continue
        meta = fresh[aid]
        got = classify(p, meta, f"{p['title']} {meta.get('abstract', '')}")
        if not got:
            continue
        r = paper_record(p, meta, *got, toolchain, ctx.snapshot)
        if aid in links:
            r["related_records"] = sorted(set(links[aid]))
        out.append(r)
        new += 1
    listed = [rid for rid, r in existing.items() if r.get("artifact_kind") == "repo-subdir"]
    gone = [rid for rid in listed if rid not in seen]
    ctx.log.append(f"{new} new logic paper(s); {len(gone)} listed paper(s) no longer in the catalog")
    if len(gone) > 0.1 * max(len(listed), 1):
        # a truncated or restructured catalog, not real removals: don't flag
        ctx.log.append(f"WARNING: {len(gone)} of {len(listed)} listed papers missing from the catalog; not flagged, check the site")
    else:
        out += [{"id": rid, "platform_status": "removed-from-catalog", "snapshot_date": ctx.snapshot} for rid in gone]

    # PaperLib area sizes from overview.json
    areas = {a["area"]: a for a in ctx.get_json(SITE + "overview.json").get("areas", [])}
    for rid, r in existing.items():
        a = areas.get(r["source_record_id"].removeprefix("PaperLib/")) if r["source_record_id"].startswith("PaperLib/") else None
        if a and a.get("module_count"):
            out.append({"id": rid, "snapshot_date": ctx.snapshot,
                        "size_note": f"{a['module_count']} 个模块，{a.get('decl_count')} 个声明，"
                                     f"{a.get('megatheorem_count')} 个 megatheorem（站点 overview.json，{(manifest.get('built_at') or '')[:10]}）"})
    return out
