# Organon：数理逻辑形式化参考清单

[English](README.md) | **中文**

本仓库收集**已有的数理逻辑形式化成果**，用作后续形式化工作的参考清单。动手形式化一个数理逻辑结果之前，可以先在这里查：

- 有没有人做过，用的是哪个证明助手；
- 代码在哪里（固定到提交或版本）；
- 覆盖到什么程度，主定理叫什么，用了哪些公理，与原命题有什么偏差；
- 依赖什么库，哪些部分可以直接复用。

覆盖的方向包括模型论、集合论、可计算性/递归论、证明论、一般逻辑与非经典逻辑、代数逻辑、λ 演算、类型论、同伦类型论/单值基础、构造数学等（与 MSC2020 的 03 大类对应，并扩展到类型论和单值基础）。逻辑相邻的工作，例如重写、程序语义、证明复杂性，收为“边缘”。

来源分两类。一类是 2026 年快速增长的 AI 参与形式化平台：Palomar、Hexagon、aiXiv、Prove2Me、Lean Pool、Tau Ceti、OpenAI math 仓库。另一类是传统的大型形式化库与档案：Mathlib、Isabelle AFP、Rocq/Coq 生态、Agda 生态（TypeTopology、agda-unimath、Cubical Agda、1Lab）、Coq-HoTT、UniMath、Metamath、Mizar、HOL 系。

## 快速使用

直接下载生成好的表格：

| 文件 | 内容 |
| --- | --- |
| [`dist/math_logic_formalizations.csv`](dist/math_logic_formalizations.csv) | 总表：中文表头，UTF-8 带 BOM，可直接用 Excel 或 Numbers 打开 |
| [`dist/math_logic_formalizations.en.csv`](dist/math_logic_formalizations.en.csv) | 同一张表，表头为英文字段名，取值为原始代号，便于程序处理 |
| [`dist/works.csv`](dist/works.csv) | 成果主表：同一数学成果在多个来源的记录合并为一行 |
| [`dist/records.jsonl`](dist/records.jsonl) | 全部记录，JSON Lines |
| [`dist/build_envs.csv`](dist/build_envs.csv) | Lean 项目的构建环境（工具链、Mathlib 版本、全部依赖） |
| [`dist/STATS.md`](dist/STATS.md) | 按来源、子方向、证明助手、代码形式的统计 |

列的含义见 [`docs/columns.md`](docs/columns.md)。按方向筛选的例子：

```python
import pandas as pd
df = pd.read_csv("dist/math_logic_formalizations.en.csv")
# 集合论中的核心工作，按证明助手分组
st = df[df.relevance.eq("core") & df.subfields.str.contains("set-theory", na=False)]
print(st.groupby("assistants").size())
# 找力迫法相关的已有形式化
print(df[df.summary.str.contains("forcing", case=False, na=False)][["title", "assistants", "code_url"]])
```

```sh
# 不装 Python：用 DuckDB 直接查询
duckdb -c "select title, assistants, code_url from 'dist/math_logic_formalizations.en.csv'
           where relevance = 'core' and subfields like '%model-theory%'"
```

## 覆盖范围

<!-- stats:start -->
数据快照：2026-12-21。记录总数 **4488**；合并后成果数 **4324**（跨来源重复 141 组）。

相关度：核心 1985，边缘 1564，未筛选 276，已排除 663

| 来源 | 类型 | 记录数 | 核心 | 边缘 | 未筛 | 排除 | 主要证明助手 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Palomar](https://palomar-registry.org) | platform | 262 | 145 | 24 | 43 | 50 | Lean 4、Metamath |
| [Hexagon](https://hexagonmath.org) | platform | 171 | 28 | 24 | 45 | 74 | Lean 4、Agda |
| [aiXiv](https://aixiv.online) | archive | 206 | 78 | 54 | 29 | 45 | Lean 4、Isabelle（逻辑未区分） |
| [arXiv](https://arxiv.org) | archive | 228 | 77 | 70 | 39 | 42 | Lean 4、Agda |
| [Zenodo](https://zenodo.org) | archive | 9 | 4 | 5 | 0 | 0 | Lean 4、Rocq/Coq |
| [OpenAI math 仓库](https://github.com/openai/math) | repo | 31 | 8 | 10 | 0 | 13 | Lean 4 |
| [Lean Pool](https://github.com/LeanPool/lean-pool) | repo | 89 | 53 | 27 | 3 | 6 | Lean 4 |
| [Tau Ceti](https://github.com/TauCetiProject/TauCeti) | library | 58 | 49 | 4 | 1 | 4 | Lean 4 |
| [Prove2Me](https://prove2.me) | platform | 128 | 61 | 48 | 0 | 19 | Lean 4 |
| [DeepMind formal-papers](https://github.com/google-deepmind/formal-papers) | repo | 1121 | 432 | 626 | 0 | 63 | Lean 4 |
| [postcutoff / ai-math-catalogue](https://github.com/icyklop/ai-math-catalogue) | catalogue | 1 | 1 | 0 | 0 | 0 | Lean 4 |
| [GitHub 搜索](https://github.com/search) | catalogue | 1279 | 483 | 375 | 116 | 305 | Lean 4、Agda |
| [大数数学（googology）专题检索](https://googology.fandom.com) | catalogue | 97 | 53 | 44 | 0 | 0 | Lean 4、Rocq/Coq |
| [Mathlib](https://github.com/leanprover-community/mathlib4) | library | 61 | 49 | 12 | 0 | 0 | Lean 4 |
| [Lean 生态其他库](https://reservoir.lean-lang.org) | library | 51 | 37 | 14 | 0 | 0 | Lean 4、Lean 3 |
| [TypeTopology](https://github.com/martinescardo/TypeTopology) | library | 62 | 21 | 27 | 0 | 14 | Agda |
| [agda-unimath](https://github.com/UniMath/agda-unimath) | library | 41 | 8 | 14 | 0 | 19 | Agda |
| [Cubical Agda 库（agda/cubical）](https://github.com/agda/cubical) | library | 42 | 19 | 22 | 0 | 1 | Agda |
| [1Lab](https://github.com/the1lab/1lab) | library | 27 | 12 | 15 | 0 | 0 | Agda |
| [Coq-HoTT 库](https://github.com/HoTT/Coq-HoTT) | library | 26 | 13 | 13 | 0 | 0 | Rocq/Coq |
| [UniMath](https://github.com/UniMath/UniMath) | library | 24 | 7 | 13 | 0 | 4 | Rocq/Coq |
| [其他类型论与同伦类型论库](https://github.com/HoTT) | library | 14 | 13 | 1 | 0 | 0 | Agda、Lean 4 |
| [Rocq/Coq 生态](https://github.com/rocq-prover/opam) | library | 143 | 103 | 40 | 0 | 0 | Rocq/Coq |
| [Archive of Formal Proofs（Isabelle）](https://www.isa-afp.org) | library | 188 | 114 | 70 | 0 | 4 | Isabelle/HOL、Isabelle/ZF |
| [Metamath](https://us.metamath.org) | library | 38 | 33 | 5 | 0 | 0 | Metamath |
| [Mizar 数学库（MML）](https://mizar.uwb.edu.pl) | library | 75 | 70 | 5 | 0 | 0 | Mizar |
| [HOL 系（HOL Light、HOL4 等）](https://github.com/jrh13/hol-light) | library | 16 | 14 | 2 | 0 | 0 | HOL Light、HOL4 |
<!-- stats:end -->

完整统计见 [`dist/STATS.md`](dist/STATS.md)。已知缺口与待办见 [`docs/gaps.md`](docs/gaps.md)。

## 数据模型

数据以 `data/` 为准，`dist/` 由脚本生成。

```
data/
  sources.yaml            来源登记表：每个来源的入口、粒度、采集方法、建议更新频率
  records/<source>.jsonl  记录：每行一条，字段见 schema/fields.yaml
  build_envs.jsonl        构建环境：<repo>@<commit> → 工具链与全部依赖（从记录里拆出，避免重复）
  overrides/*.yaml        人工修订：相关度筛选、成果合并/拆分；应用后这些字段被锁定
schema/
  fields.yaml             字段定义（键名、中文列名、类型、必填、说明）
  vocab.yaml              受控词表（相关度、子方向、证明助手、代码形式、AI 参与类别）
```

和旧版单张 CSV（[`legacy/math_logic_formalizations.v1.csv`](legacy/math_logic_formalizations.v1.csv)，37 列）相比，主要改动：

- **一个来源一个文件，一条记录一行 JSON。** 多值字段是真正的列表，不再用分隔符拼接；git diff 能看出每次更新改了哪条记录。
- **受控词表。** 相关度、子方向、证明助手、代码形式、AI 参与都用代号，构建时再换成中文；自由文本另放在 `*_note` 列。
- **拆出重复的大字段。** 依赖列表（旧表中单格可达 3.7 KB）移到 `build_envs.jsonl`；参考文献改为结构化对象。
- **新增列：** `work_id`（跨来源成果 ID）、`year`、`tags`、`ref`（未固定提交时的分支或版本）、`assistant_evidence`（证明助手是看过代码还是论文声称）、`ai_involvement`（AI 参与类别）、`license`、`manual_fields`（人工锁定字段）。
- **校验。** `python -m mlf validate` 检查必填项、类型、词表、URL、提交哈希和 ID 唯一性，CI 每次提交都会跑。

## 更新数据

需要 Python 3.11+ 和 `pip install -r requirements.txt`。

```sh
python -m mlf validate              # 校验
python -m mlf collect --list        # 列出自动采集器
python -m mlf collect arxiv palomar # 运行指定采集器（需要网络）
python -m mlf apply-overrides       # 应用 data/overrides 中的人工修订
python -m mlf works                 # 重新计算跨来源成果 ID
python -m mlf build                 # 生成 dist/、docs/columns.md 与 README 中的统计
```

**自动采集。** 更新快的来源有采集器（`mlf/collectors/`）。[`update.yml`](.github/workflows/update.yml) 每周一运行一次，结果以 Pull Request 形式提交，人工看过再合并。新发现的条目一律标为 `unscreened`（未筛选），由人来判断相关度。

| 采集器 | 来源 | 做什么 |
| --- | --- | --- |
| `arxiv` | arXiv | 最近 14 天 math.LO / cs.LO 中提到证明助手的论文，只增不改 |
| `palomar` | Palomar | 按 MSC 03 与 math.LO / cs.LO 增量拉取登记记录 |
| `aixiv` | aiXiv | math.LO / cs.LO 中带代码链接的论文 |
| `openai_math` | OpenAI math | 刷新提交号，发现新的逻辑相关结果家族 |
| `leanpool` | Lean Pool | 读项目卡片，按 MSC 与标签筛选 |
| `lib_dirs` | Mathlib、Tau Ceti、TypeTopology、agda-unimath、Cubical Agda、1Lab、Coq-HoTT、UniMath | 刷新各目录的提交号与文件数，发现新目录 |
| `afp` | Isabelle AFP | 从 AFP 元数据读取 Logic 主题下的全部条目 |
| `rocq_opam` | Rocq opam 仓库 | category 标签与逻辑相关的包 |
| `metamath` | Metamath set.mm | 刷新各章节的定理数 |
| `github_search` | GitHub 搜索 | 逻辑相关 topic（set-theory、model-theory、homotopy-type-theory 等）下、Lean / Agda / Rocq / Isabelle 语言、清单中还没有的仓库 |
| `deepmind_formal_papers` | DeepMind formal-papers | 站点目录中新出现、arXiv 分类含 math.LO / cs.LO 的论文（分类缓存在 `data/cache/`，只为新编号查询 arXiv）；相关度按分类规则直接给出，不标 `unscreened`；刷新每篇的统计字段，标出已从目录移除的论文 |

**手工采集。** 没有采集器的来源（Mizar、HOL 系、Zenodo、Hexagon、Prove2Me 等）按 [`docs/manual-collection.md`](docs/manual-collection.md) 的规范补充。

**人工修订。** 不要直接改采集器会覆盖的字段，应在 `data/overrides/` 写 YAML，再运行 `apply-overrides`。被修订的字段会写进该记录的 `manual_fields`，之后采集器不会覆盖。

## 已知局限

- **没有编译验证。** 没有跑过 `lake build`、Comparator 或各库的构建，`sorry数` 多为作者自报。
- **分类可能有误。** 分类依赖作者自填的 MSC、arXiv 分类和平台标签。大型库目录的“子方向”和“描述”由人工或 AI 根据目录说明撰写，未经领域专家逐条核对。
- **快照会过时。** 部分大型库的记录只记了分支（`ref`），没有固定提交；运行 `lib_dirs` 采集器会补上提交号。
- **去重是启发式的。** 跨来源合并依据同一论文、同一代码位置、相似标题，可能误合或漏合，可用 `merge_works` / `split_works` 修正。

## 许可

- 数据（`data/`、`dist/`）：[CC BY 4.0](LICENSE-DATA)。记录中引用的摘要和描述版权归原作者或原平台。
- 代码（`mlf/`、`tests/`）：[MIT](LICENSE)。

## 引用

见 [`CITATION.cff`](CITATION.cff)。
