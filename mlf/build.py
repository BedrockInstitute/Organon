"""Generate dist/ from data/.

dist/math_logic_formalizations.csv     中文表头、词表翻成中文，UTF-8 BOM（Excel 直接打开）
dist/math_logic_formalizations.en.csv  英文字段名、原始代号（便于程序处理）
dist/records.jsonl                     全部记录合并
dist/works.csv                         成果主表（同一成果跨来源合并）
dist/build_envs.csv                    构建环境（依赖列表）
dist/STATS.md                          统计
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from collections import Counter, defaultdict

from .core import (DATA_DIR, DIST_DIR, ROOT, all_records, fields, read_jsonl,
                   sources, validate_all, vocab)


def _fmt_ref(x) -> str:
    if not isinstance(x, dict):
        return str(x)
    if x.get("raw"):
        return x["raw"]
    parts = [x.get("kind", ""), x.get("role", ""), x.get("title", ""), x.get("authors", ""),
             x.get("venue", ""), x.get("year", ""), x.get("url", "")]
    parts = ["; ".join(map(str, p)) if isinstance(p, list) else str(p) for p in parts]
    return " | ".join(p for p in parts if p)


def cell(rec: dict, f: dict, zh: bool) -> str:
    v = rec.get(f["key"])
    if v is None:
        return ""
    voc = vocab().get(f.get("vocab", ""), {}) if zh else {}
    if f["type"] == "list[ref]":
        return " ‖ ".join(_fmt_ref(x) for x in v)
    if isinstance(v, list):
        return "; ".join(voc.get(x, x) for x in v)
    if isinstance(v, dict):
        if f["key"] == "file_counts" and zh:
            return "; ".join(f"{vocab()['assistants'].get(k, k)}:{n}" for k, n in v.items())
        return "; ".join(f"{k}:{n}" for k, n in v.items())
    if isinstance(v, bool):
        return ("是" if v else "否") if zh else ("true" if v else "false")
    return voc.get(v, v) if isinstance(v, str) else str(v)


def write_csv(path, recs, zh: bool) -> None:
    fs = fields()
    with path.open("w", encoding="utf-8-sig" if zh else "utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([f["zh"] if zh else f["key"] for f in fs])
        for r in recs:
            w.writerow([cell(r, f, zh) for f in fs])


def sort_key(r):
    rank = {"core": 0, "boundary": 1, "unscreened": 2, "excluded": 3}
    return (rank.get(r["relevance"], 9), r["source"], r["id"])


def write_stats(recs) -> str:
    voc = vocab()
    src = sources()
    lines = ["# 统计", "", f"记录总数 **{len(recs)}**；"]
    works = [json.loads(l) for l in (DIST_DIR / "works.jsonl").open(encoding="utf-8")] \
        if (DIST_DIR / "works.jsonl").exists() else []
    if works:
        lines[-1] += f"合并后成果数 **{len(works)}**（跨来源重复 {sum(1 for w in works if len(w['records']) > 1)} 组）。"
    rel = Counter(r["relevance"] for r in recs)
    lines += ["", "相关度：" + "，".join(f"{voc['relevance'][k]} {rel[k]}" for k in voc["relevance"] if rel[k]), ""]

    lines += ["## 按来源", "", "| 来源 | 类型 | 记录数 | 核心 | 边缘 | 未筛 | 排除 | 主要证明助手 |", "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |"]
    by_src = defaultdict(list)
    for r in recs:
        by_src[r["source"]].append(r)
    for s, meta in src.items():
        rs = by_src.get(s, [])
        if not rs:
            continue
        c = Counter(r["relevance"] for r in rs)
        a = Counter(x for r in rs for x in r.get("assistants", []))
        top = "、".join(voc["assistants"].get(k, k) for k, _ in a.most_common(2))
        lines.append(f"| [{meta['name']}]({meta['url']}) | {meta['kind']} | {len(rs)} | {c['core']} | {c['boundary']} | {c['unscreened']} | {c['excluded']} | {top} |")

    def table(title, key, vocab_name):
        cnt = Counter()
        core = Counter()
        for r in recs:
            if r["relevance"] == "excluded":
                continue
            vals = r.get(key, [])
            for v in (vals if isinstance(vals, list) else [vals]):
                cnt[v] += 1
                if r["relevance"] == "core":
                    core[v] += 1
        out = ["", f"## {title}", "", "| 取值 | 记录数（不含已排除） | 其中核心 |", "| --- | ---: | ---: |"]
        for k, n in cnt.most_common():
            out.append(f"| {voc[vocab_name].get(k, k)} | {n} | {core[k]} |")
        return out

    lines += table("按子方向", "subfields", "subfields")
    lines += table("按证明助手", "assistants", "assistants")
    lines += table("按代码形式", "artifact_kind", "artifact_kind")
    lines += recent(recs)
    return "\n".join(lines) + "\n"


def recent(recs, days: int = 7) -> list[str]:
    """Records first published in the `days` days up to the snapshot date (by published_date)."""
    snap = max((r.get("snapshot_date", "") for r in recs), default="")
    if not snap:
        return []
    since = (dt.date.fromisoformat(snap) - dt.timedelta(days=days - 1)).isoformat()
    rs = sorted((r for r in recs if since <= r.get("published_date", "") <= snap),
                key=lambda r: (r["published_date"], r["id"]), reverse=True)
    voc, src = vocab(), sources()
    out = ["", f"## 近 {days} 天发布（{since} 至 {snap}）", "",
           "按 `published_date`（首版、登记或仓库创建日期）统计；只有 arXiv、aiXiv、Hexagon、Palomar、GitHub 搜索记录这个日期。", ""]
    if not rs:
        return out + ["无。"]
    c = Counter((r["source"], r["relevance"]) for r in rs)
    out += ["| 来源 | 核心 | 边缘 | 未筛 | 排除 |", "| --- | ---: | ---: | ---: | ---: |"]
    for s in dict.fromkeys(r["source"] for r in sorted(rs, key=lambda r: r["source"])):
        out.append(f"| {src.get(s, {}).get('name', s)} | {c[s, 'core']} | {c[s, 'boundary']} | {c[s, 'unscreened']} | {c[s, 'excluded']} |")
    out += ["", "| 日期 | 相关度 | 记录 |", "| --- | --- | --- |"]
    for r in rs:
        if r["relevance"] != "excluded":
            title = r["title"].replace("|", "\\|").replace("\n", " ")[:120]
            out.append(f"| {r['published_date']} | {voc['relevance'][r['relevance']]} | [{title}]({r['record_url']}) |")
    return out


def write_columns_doc() -> None:
    voc = vocab()
    out = ["# 列定义", "", "由 `python -m mlf docs` 从 `schema/fields.yaml` 生成，不要手改。", "",
           "| 字段 | 中文列名 | 类型 | 必填 | 说明 |", "| --- | --- | --- | --- | --- |"]
    for f in fields():
        doc = f.get("doc", "")
        if f.get("vocab"):
            doc = (doc + "；" if doc else "") + f"取值见词表 `{f['vocab']}`"
        out.append(f"| `{f['key']}` | {f['zh']} | {f['type']} | {'是' if f.get('required') else ''} | {doc.replace('|', '/')} |")
    out += ["", "## 词表", ""]
    for name, table in voc.items():
        if name == "en":
            continue
        out += [f"### `{name}`", "", "| 代号 | 含义 |", "| --- | --- |"]
        out += [f"| `{k}` | {v} |" for k, v in table.items()]
        out.append("")
    (ROOT / "docs" / "columns.md").write_text("\n".join(out), encoding="utf-8")


def english_summary(recs) -> str:
    voc, en = vocab(), vocab().get("en", {})
    works = read_jsonl(DIST_DIR / "works.jsonl") if (DIST_DIR / "works.jsonl").exists() else []
    rel = Counter(r["relevance"] for r in recs)
    lines = [f"**{len(recs)}** records, merged into **{len(works)}** works "
             f"({sum(1 for w in works if len(w['records']) > 1)} cross-source duplicate groups).", "",
             "Relevance: " + ", ".join(f"{en.get('relevance', {}).get(k, k)} {rel[k]}" for k in voc["relevance"] if rel[k]), "",
             "| Source | Kind | Records | Core | Boundary | Unscreened | Excluded | Main proof assistants |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |"]
    by_src = defaultdict(list)
    for r in recs:
        by_src[r["source"]].append(r)
    for s, meta in sources().items():
        rs = by_src.get(s, [])
        if not rs:
            continue
        c = Counter(r["relevance"] for r in rs)
        a = Counter(x for r in rs for x in r.get("assistants", []))
        top = ", ".join(en.get("assistants", {}).get(k) or voc["assistants"].get(k, k) for k, _ in a.most_common(2))
        lines.append(f"| [{meta.get('name_en') or meta['name']}]({meta['url']}) | {meta['kind']} | {len(rs)} | "
                     f"{c['core']} | {c['boundary']} | {c['unscreened']} | {c['excluded']} | {top} |")
    return "\n".join(lines)


def _inject(path, body: str) -> None:
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    start, end = "<!-- stats:start -->", "<!-- stats:end -->"
    if start not in text or end not in text:
        return
    pre, rest = text.split(start, 1)
    post = rest.split(end, 1)[1]
    path.write_text(f"{pre}{start}\n{body}\n{end}{post}", encoding="utf-8")


def update_readme(stats: str, recs) -> None:
    """Put headline numbers and the per-source table into README.md (en) and README.zh-CN.md."""
    snap = max((r.get("snapshot_date", "") for r in recs), default="")
    zh = stats.split("\n## 按子方向")[0].replace("# 统计\n\n", "").replace("## 按来源\n\n", "")
    _inject(ROOT / "README.zh-CN.md", f"数据快照：{snap}。" + zh.strip())
    _inject(ROOT / "README.md", f"Snapshot: {snap}. " + english_summary(recs))


def build() -> None:
    errs = validate_all()
    if errs:
        for e in errs[:50]:
            print(e)
        raise SystemExit(f"{len(errs)} validation problem(s); fix them before building")
    recs = sorted(all_records(), key=sort_key)
    DIST_DIR.mkdir(exist_ok=True)
    write_csv(DIST_DIR / "math_logic_formalizations.csv", recs, zh=True)
    write_csv(DIST_DIR / "math_logic_formalizations.en.csv", recs, zh=False)
    with (DIST_DIR / "records.jsonl").open("w", encoding="utf-8") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    wpath = DIST_DIR / "works.jsonl"
    if wpath.exists():
        voc = vocab()
        by_id = {r["id"]: r for r in recs}
        with (DIST_DIR / "works.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["成果ID", "标题", "相关度", "子方向", "证明助手", "来源", "记录数", "记录ID", "代码直达链接"])
            for wk in sorted(read_jsonl(wpath), key=lambda x: (x["relevance"] != "core", x["title"])):
                urls = [by_id[m].get("code_url", "") for m in wk["records"] if m in by_id]
                w.writerow([wk["work_id"], wk["title"], voc["relevance"].get(wk["relevance"], wk["relevance"]),
                            "; ".join(voc["subfields"].get(s, s) for s in wk["subfields"]),
                            "; ".join(voc["assistants"].get(a, a) for a in wk["assistants"]),
                            "; ".join(wk["sources"]), len(wk["records"]), "; ".join(wk["records"]),
                            "; ".join(dict.fromkeys(u for u in urls if u))])
    epath = DATA_DIR / "build_envs.jsonl"
    if epath.exists():
        with (DIST_DIR / "build_envs.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["构建环境", "仓库", "提交", "Lean工具链", "Mathlib版本", "依赖"])
            for e in read_jsonl(epath):
                deps = "; ".join(d.get("raw") or f"{d['name']}@{d['rev']} {d['url']}" for d in e.get("dependencies", []))
                w.writerow([e["key"], e["repo"], e["commit"], e.get("lean_toolchain", ""), e.get("mathlib_rev", ""), deps])
    stats = write_stats(recs)
    (DIST_DIR / "STATS.md").write_text(stats, encoding="utf-8")
    write_columns_doc()
    update_readme(stats, recs)
    print(f"built dist/ from {len(recs)} records")
