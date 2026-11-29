"""One-off migration of legacy/math_logic_formalizations.v1.csv into data/records/*.jsonl.

Kept in the repo so the conversion is reproducible and auditable.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict

from .core import DATA_DIR, ROOT, write_jsonl

LEGACY = ROOT / "legacy" / "math_logic_formalizations.v1.csv"

SOURCE_MAP = {
    "OpenAI math 仓库": "openai-math",
    "Palomar": "palomar",
    "Hexagon": "hexagon",
    "Lean Pool": "leanpool",
    "Tau Ceti": "tauceti",
    "aiXiv": "aixiv",
    "arXiv": "arxiv",
    "arXiv 附属文件": "arxiv",
    "Zenodo": "zenodo",
    "postcutoff 目录 / Lean Pool": "postcutoff",
    "Prove2Me": "prove2me",
}

SUBFIELD_KW = [
    ("同伦类型论", "hott"),
    ("类型论", "type-theory"),
    ("纯类型系统", "type-theory"),
    ("λ演算", "lambda-calculus"),
    ("集合论拓扑", "set-theory"),
    ("set-theoretic topology", "set-theory"),
    ("集合论", "set-theory"),
    ("模型论", "model-theory"),
    ("可计算性", "computability"),
    ("递归论", "computability"),
    ("证明复杂性", "complexity"),
    ("证明论", "proof-theory"),
    ("构造数学", "constructive-math"),
    ("范畴逻辑", "categorical-logic"),
    ("代数逻辑", "algebraic-logic"),
    ("域理论", "semantics"),
    ("哲学逻辑", "philosophical-logic"),
    ("模态逻辑", "nonclassical-logic"),
    ("模糊逻辑", "nonclassical-logic"),
    ("非经典逻辑", "nonclassical-logic"),
    ("Medvedev", "nonclassical-logic"),
    ("一般逻辑", "general-logic"),
]

ASSISTANT_MAP = {
    "Lean 4": ["lean4"],
    "Lean 4（文中声称）": ["lean4"],
    "Lean 4（文中提及）": ["lean4"],
    "Lean 4（仅核心论证，文中声称）": ["lean4"],
    "Isabelle（文中提及）": ["isabelle"],
    "Isabelle/HOL": ["isabelle-hol"],
    "Agda": ["agda"],
    "Rocq/Coq": ["rocq"],
    "Rocq/Coq（另有证书检查器）": ["rocq"],
    "Agda; Rocq/Coq": ["agda", "rocq"],
    "Lean 4; Metamath": ["lean4", "metamath"],
    "SAT 求解 + LRAT 证书": ["sat-certificate"],
    "(仓库内未见证明助手源文件)": ["none"],
    "（支持材料包，证明助手未核实）": ["other"],
}

FILECOUNT_MAP = {"Lean 4": "lean4", "Rocq": "rocq", "Rocq/Coq": "rocq", "Coq": "rocq",
                 "Agda": "agda", "Isabelle": "isabelle", "Metamath": "metamath"}


def split_multi(s: str, sep: str = ";") -> list[str]:
    return [x.strip() for x in s.split(sep) if x.strip()]


def subfields_of(s: str) -> list[str]:
    out = []
    for part in split_multi(s):
        for kw, code in SUBFIELD_KW:
            if kw in part:
                if code not in out:
                    out.append(code)
                break
    return out


def subfield_note_of(s: str) -> str:
    notes = re.findall(r"（([^）]*)）", s)
    return "；".join(notes)


def relevance_of(s: str, source: str) -> tuple[str, str]:
    if s.startswith("核心"):
        return "core", s[2:].strip("（）")
    if s.startswith("边界"):
        return "boundary", s[2:].strip("（）")
    if s.startswith("平台标为逻辑"):
        return "unscreened", "Prove2Me 领域标签" + s[len("平台标为逻辑"):]
    return "unscreened", s


def artifact_of(form: str, host: str) -> tuple[str, str]:
    if form.startswith("平台托管"):
        return "platform-hosted", form
    if form.startswith("GitHub 仓库子目录（大型库）"):
        return "library-module", ""
    if form.startswith("GitHub 仓库子目录"):
        return "repo-subdir", form
    if form.startswith("GitHub 仓库"):
        return "repo", form if "固定提交" in form else ""
    if form.startswith("arXiv 附属文件"):
        return "arxiv-ancillary", form
    if form.startswith("Zenodo"):
        return "zenodo", form
    if form.startswith("未找到"):
        return "not-found", form
    if form.startswith("仅"):
        return "paper-only", form
    return "not-found", form


def file_counts_of(s: str) -> tuple[dict, str]:
    if s.startswith("已提交定理数"):
        return {}, s.replace(":", " ")
    out = {}
    for part in split_multi(s):
        if ":" in part:
            name, n = part.rsplit(":", 1)
            code = FILECOUNT_MAP.get(name.strip())
            if code and n.strip().isdigit():
                out[code] = int(n)
    return out, ""


def refs_of(s: str) -> list[dict]:
    out = []
    for raw in [x.strip() for x in s.split("‖") if x.strip()]:
        parts = [p.strip() for p in raw.split(" | ")]
        ref = {"raw": raw}
        if len(parts) >= 3:
            ref = {"kind": parts[0], "role": parts[1], "title": parts[2]}
            if len(parts) > 3 and parts[3]:
                ref["authors"] = parts[3]
            rest = [p for p in parts[4:] if p]
            urls = [p for p in rest if p.startswith("http")]
            other = [p for p in rest if not p.startswith("http")]
            if urls:
                ref["url"] = urls[0]
            if other:
                ref["venue"] = " | ".join(other)
        out.append(ref)
    return out


def ai_category(note: str, source: str) -> str:
    n = note.lower()
    if not note:
        return "unknown"
    if "provenance: human" in n:
        return "human"
    if "provenance: mix" in n:
        return "mixed"
    if "provenance: ai" in n:
        return "ai-generated"
    if n.startswith("manual") and "agent" in n:
        return "mixed"
    if n.startswith("manual"):
        return "human"
    if "ai-generated" in n or "agent" in n or "openai" in n or "ai 实现" in n or "ai 代理" in n:
        return "ai-generated"
    return "unknown"


def sorry_of(s: str) -> tuple[int | None, str]:
    m = re.match(r"^(\d+)(?:（(.*)）)?$", s)
    if not m:
        return None, s
    return int(m.group(1)), m.group(2) or ""


def original_of(s: str) -> tuple[bool | None, str]:
    if s.startswith("是"):
        return True, s[1:].strip("（）")
    if s.startswith("否"):
        return False, ""
    return None, ""


def repo_url(s: str) -> str:
    return s.rstrip("/").removesuffix(".git") if s else ""


def year_of(r: dict) -> int | None:
    for k in ("记录ID", "提交日期"):
        m = re.search(r"(20\d\d)-\d\d-\d\d", r[k])
        if m:
            return int(m.group(1))
    m = re.search(r"\b(2[0-9])(\d\d)\.\d{4,5}\b", r["记录ID"] + " " + r["记录链接"])
    if m:
        return 2000 + int(m.group(1))
    return None


def deps_of(s: str) -> list[dict]:
    out = []
    for part in split_multi(s):
        m = re.match(r"^(.*?)@([0-9a-f]+)\s+(\S+)$", part)
        if m:
            out.append({"name": m.group(1).strip("«»"), "rev": m.group(2), "url": m.group(3)})
        else:
            out.append({"raw": part})
    return out


def related_of(s: str) -> list[str]:
    out = []
    for part in split_multi(s):
        out.append(part.replace("：", ": ", 1) if "：" in part[:20] else part)
    return out


def local_id(source: str, rid: str) -> str:
    rid = re.sub(r"^(arxiv|hexagon|aixiv|zenodo)[-:]", "", rid.strip(), flags=re.I)
    if source in ("arxiv", "hexagon", "aixiv"):
        rid = re.sub(r"^(\d{4}\.\d{4,5})v\d+$", r"\1", rid)
    if source == "palomar":
        m = re.match(r"^(PALOMAR-\S+)\s+v(\d+)$", rid)
        if m:
            return m.group(1)
    if source == "openai-math":
        return rid.replace("family ", "family-")
    if source == "arxiv":
        return rid.removeprefix("arXiv:")
    if source == "zenodo":
        return rid.removeprefix("zenodo:")
    if source == "aixiv":
        return rid.removeprefix("aixiv-")
    if source == "hexagon":
        return rid.removeprefix("hexagon-")
    if source == "prove2me":
        return rid
    return rid


def migrate() -> dict[str, list[dict]]:
    rows = list(csv.DictReader(LEGACY.open(encoding="utf-8-sig")))
    by_source: dict[str, list[dict]] = defaultdict(list)
    envs: dict[str, dict] = {}
    seen_ids = set()
    for r in rows:
        src = SOURCE_MAP[r["平台"]]
        lid = local_id(src, r["记录ID"])
        rid = f"{src}:{lid}"
        n = 2
        while rid in seen_ids:
            rid = f"{src}:{lid}#{n}"; n += 1
        seen_ids.add(rid)
        rel, basis = relevance_of(r["相关度"], src)
        kind, anote = artifact_of(r["代码形式"], r["代码主机"])
        fcounts, size_note = file_counts_of(r["形式化文件数"])
        sorry, sorry_note = sorry_of(r["sorry数"])
        orig, onote = original_of(r["原创结果"])
        subdir = r["项目子目录"]
        if subdir == "(仓库根目录)":
            subdir = ""
        rec = {
            "id": rid,
            "source": src,
            "source_record_id": r["记录ID"],
            "record_url": r["记录链接"],
            "relevance": rel,
            "relevance_basis": basis,
            "subfields": subfields_of(r["子方向"]) if not r["子方向"].startswith("Prove2Me") else [],
            "subfield_note": subfield_note_of(r["子方向"]) if not r["子方向"].startswith("Prove2Me")
                             else r["子方向"].replace("Prove2Me 领域: ", "Prove2Me 领域：").strip(),
            "title": r["标题"],
            "authors": [a.removeprefix("任务发起人: ") for a in split_multi(r["作者"])],
            "summary": r["描述"],
            "year": year_of(r),
            "arxiv_classes": split_multi(r["arXiv分类"]),
            "msc2020": split_multi(r["MSC2020"]),
            "assistants": ASSISTANT_MAP.get(r["证明助手"], ["other"]),
            "assistant_evidence": ("claimed" if ("声称" in r["证明助手"] or "提及" in r["证明助手"])
                                   else "unverified" if "未核实" in r["证明助手"]
                                   else "files" if r["仓库"] or kind in ("arxiv-ancillary",)
                                   else "claimed"),
            "artifact_kind": kind,
            "artifact_note": anote,
            "code_host": r["代码主机"],
            "repo": repo_url(r["仓库"]),
            "commit": r["提交"],
            "commit_date": r["提交日期"],
            "subdir": subdir,
            "code_url": r["代码直达链接"],
            "mirrors": re.findall(r"https?://[^\s（）;]+", r["存档或镜像"]),
            "main_declarations": split_multi(r["主定理声明"]),
            "permitted_axioms": (split_multi(r["允许公理"]) if "准入" not in r["允许公理"] else []),
            "sorry_count": sorry,
            "sorry_note": sorry_note,
            "lean_toolchain": r["Lean工具链"],
            "mathlib_rev": r["Mathlib版本"],
            "file_counts": fcounts,
            "size_note": size_note,
            "references": refs_of(r["原始来源文献"]),
            "original_result": orig,
            "original_note": onote,
            "ai_involvement": ai_category(r["AI参与"], src),
            "ai_note": r["AI参与"],
            "review_status": r["审查状态"],
            "scope": r["形式化范围"],
            "fidelity_notes": r["忠实性偏差说明"],
            "related_papers": [u for u in split_multi(r["关联论文或记录"]) if u.startswith("http")],
            "related_records": related_of(r["相关的其他记录"]),
            "platform_status": r["平台状态"],
            "notes": "；".join(x for x in [r["备注"], ("Lean Pool 准入要求只用标准公理" if "准入" in r["允许公理"] else "")] if x),
            "snapshot_date": r["数据快照日期"],
        }
        if r["平台"] == "arXiv 附属文件":
            rec["notes"] = "；".join(x for x in [rec["notes"], "旧表平台列为“arXiv 附属文件”"] if x)
        if r["其他依赖"] and rec["repo"] and rec["commit"]:
            key = f"{rec['repo'].removeprefix('https://github.com/')}@{rec['commit']}"
            envs[key] = {"key": key, "repo": rec["repo"], "commit": rec["commit"],
                         "lean_toolchain": rec["lean_toolchain"], "mathlib_rev": rec["mathlib_rev"],
                         "dependencies": deps_of(r["其他依赖"])}
            rec["build_env"] = key
        by_source[src].append(rec)
    for src, recs in by_source.items():
        write_jsonl(DATA_DIR / "records" / f"{src}.jsonl", recs)
    import json
    with (DATA_DIR / "build_envs.jsonl").open("w", encoding="utf-8") as fh:
        for k in sorted(envs):
            fh.write(json.dumps(envs[k], ensure_ascii=False) + "\n")
    return by_source
