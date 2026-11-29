# 手工/半自动采集规范

本仓库是一份**参考清单**：以后要形式化某个数理逻辑结果时，先在这里查有没有前人做过、在哪个证明助手里、代码在哪、覆盖到什么程度。采集时一切以“能帮人找到可复用的前人工作”为准。

## 一行记录对应什么

- 平台/论文类来源：一条登记、一篇论文、一个任务。
- 大型库：**一个主题目录或一组定理**（例：Mathlib `Mathlib/ModelTheory/Satisfiability`、TypeTopology `source/Ordinals`、coq-library-undecidability 的 `H10/`）。粒度要细到能看出“这里有 Löwenheim–Skolem”“这里有 Gödel 第一不完全性”，但不要细到单个引理。
- 条目型档案：一个条目（AFP 条目、Mizar 文章、opam 包）。

## 写法

1. 读 `schema/fields.yaml`（字段）、`schema/vocab.yaml`（受控词表）、`data/sources.yaml`（来源 slug）。
2. 每条记录是一个 JSON 对象，写到 `data/records/<source>.jsonl`（同一来源多人并行时用 `<source>.<part>.jsonl`）。用 Python 生成，最后调 `mlf.core.write_jsonl(path, records)`，它会排序字段、去掉空值。
3. 运行 `python3 -m mlf validate data/records/<file>.jsonl`，直到 0 problem。辅助脚本放在仓库外时，用 `PYTHONPATH=<仓库根目录>` 让它能 `import mlf`。

## 字段要点

| 字段 | 规则 |
| --- | --- |
| `id` | `<source>:<来源内编号>`，编号用来源自己的稳定名字（AFP 条目名、MML 文章名、目录路径）。 |
| `relevance` | `core`：内容就是数理逻辑（MSC 03 实质内容、λ 演算、可计算性、类型论/同伦类型论基础、构造数学基础）。`boundary`：逻辑相邻（重写、程序语义、证明检验、序理论、范畴论中与逻辑无关的部分等）。不相关的不要收。 |
| `relevance_basis` | 简短写依据，如 `AFP 主题 Logic/Set theory`、`MSC 03C`、`目录内容：序数算术`。 |
| `subfields` | vocab 中的代号，可多个，主方向放第一个。 |
| `subfield_note` | 中文细分方向，如 `Gödel 不完全性`、`描述集合论`、`单值公理与结构恒等原理`。 |
| `summary` | 用一到三句话说清这里**形式化了哪些定理/构造**（可用英文原文摘要，过长时节选，≤ 800 字符）。这是最重要的列。 |
| `main_declarations` | 能看到时列出关键定理名（如 `FirstOrder.Language.Theory.IsComplete`、`goedel_first_incompleteness`）。 |
| `assistants` / `assistant_evidence` | 证明助手代号；大型官方/社区库用 `library`，看过源文件用 `files`。 |
| `artifact_kind` | 库目录用 `library-module`，AFP/MML/opam 条目用 `library-entry`，独立仓库用 `repo`。 |
| `repo` / `ref` / `commit` / `subdir` / `code_url` | `repo` 是仓库根 URL；没有亲眼看到提交哈希就**不要填 commit**，改填 `ref`（如 `master`、`AFP 2025-1`）。`code_url` 指向该目录或条目的浏览页。 |
| `year` | 首次发布年份（AFP 条目日期、MML 文章年份、仓库创建年份）；不知道就留空。 |
| `references` | 对象列表 `{kind, role, title, authors, venue, url}`，例如所依据的教材或论文。 |
| `ai_involvement` | 传统库一般为 `human`；不确定填 `unknown`。 |
| `snapshot_date` | 采集当天日期（YYYY-MM-DD）。 |

## 原则

- **不编造**。只写从页面上读到的信息；读不到的字段留空。宁可少写字段，不要猜。
- 不确定是否相关时，收为 `boundary` 并在 `notes` 写原因。
- 同一成果在多个来源出现时各记一行，在 `related_records` 写对方 id 或 URL；去重由 `python3 -m mlf works` 统一处理。
