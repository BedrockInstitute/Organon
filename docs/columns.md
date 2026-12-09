# 列定义

由 `python -m mlf docs` 从 `schema/fields.yaml` 生成，不要手改。

| 字段 | 中文列名 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | 记录ID | str | 是 | 全局唯一，格式 `<source>:<来源内编号>`，一经发布不再改动 |
| `source` | 来源 | str | 是 | 来源代号，见 data/sources.yaml |
| `source_record_id` | 来源内编号 | str | 是 | 平台或库内的原始编号，如 `PALOMAR-2026-08-19-000002 v3`、AFP 条目名、opam 包名 |
| `record_url` | 记录链接 | url | 是 | 平台页面、条目页或库模块的浏览链接 |
| `work_id` | 成果ID | str |  | 由 `python -m mlf works` 生成：不同来源中同一数学成果共用一个 ID |
| `relevance` | 相关度 | str | 是 | 取值见词表 `relevance` |
| `relevance_basis` | 相关度依据 | str |  | 如 `MSC 03E35`、`AFP 主题 Logic/Set theory`、`人工判断：内容是 ReLU 网络` |
| `subfields` | 子方向 | list[str] |  | 可多选；第一个视为主方向；取值见词表 `subfields` |
| `subfield_note` | 子方向说明 | str |  | 更细的方向，如 `Hilbert 第十问题`、`描述集合论` |
| `title` | 标题 | str | 是 |  |
| `authors` | 作者 | list[str] |  |  |
| `summary` | 描述 | str |  |  |
| `year` | 年份 | int |  | 首次发布或登记的年份 |
| `published_date` | 发布日期 | date |  | 首次发布或登记的日期（YYYY-MM-DD）：arXiv/aiXiv/Hexagon 的首版日期、Palomar 登记日期、GitHub 仓库创建日期；采集器自动填写 |
| `arxiv_classes` | arXiv分类 | list[str] |  |  |
| `msc2020` | MSC2020 | list[str] |  |  |
| `tags` | 标签 | list[str] |  | 自由标签，小写短横线，如 `forcing`、`incompleteness`、`cubical`、`statement-only` |
| `assistants` | 证明助手 | list[str] | 是 | 取值见词表 `assistants` |
| `assistant_evidence` | 证明助手依据 | str |  | 取值见词表 `assistant_evidence` |
| `artifact_kind` | 代码形式 | str | 是 | 取值见词表 `artifact_kind` |
| `artifact_note` | 代码形式说明 | str |  |  |
| `code_host` | 代码主机 | str |  | github.com、gitlab.com、isa-afp.org、zenodo.org 等 |
| `repo` | 仓库 | url |  | 仓库根 URL，不带 .git |
| `ref` | 分支或标签 | str |  | 未固定提交时记录所看的分支或版本，如 `master`、`AFP 2025`、`MML 5.94.1493` |
| `commit` | 提交 | str |  | 40 位提交哈希 |
| `commit_date` | 提交日期 | str |  |  |
| `subdir` | 项目子目录 | str |  | 空串表示仓库根目录 |
| `code_url` | 代码直达链接 | url |  | 固定提交（或分支）下的目录或文件链接 |
| `mirrors` | 存档或镜像 | list[url] |  |  |
| `main_declarations` | 主定理声明 | list[str] |  |  |
| `permitted_axioms` | 允许公理 | list[str] |  |  |
| `sorry_count` | sorry数 | int |  | 未完成证明数；空表示未知 |
| `sorry_note` | sorry说明 | str |  | 数字来源：自报、本地检索、平台准入规则等 |
| `lean_toolchain` | Lean工具链 | str |  |  |
| `mathlib_rev` | Mathlib版本 | str |  |  |
| `build_env` | 构建环境 | str |  | 指向 data/build_envs.jsonl 的键（`<repo>@<commit>`），那里列出全部依赖 |
| `file_counts` | 形式化文件数 | dict |  | 按证明助手代号计数，如 {"lean4": 975} |
| `size_note` | 规模说明 | str |  | 文件数以外的规模信息，如 `已提交定理数 14`、`约 1200 条定理` |
| `references` | 原始来源文献 | list[ref] |  | 对象列表：{kind, role, title, authors, venue, url}；迁移来的旧数据保留 raw |
| `original_result` | 原创结果 | bool |  | true = 结果首次由本形式化或配套论文给出 |
| `original_note` | 原创说明 | str |  |  |
| `ai_involvement` | AI参与类别 | str |  | 取值见词表 `ai_involvement` |
| `ai_note` | AI参与说明 | str |  |  |
| `review_status` | 审查状态 | str |  |  |
| `scope` | 形式化范围 | str |  |  |
| `fidelity_notes` | 忠实性偏差说明 | str |  |  |
| `related_papers` | 关联论文 | list[url] |  |  |
| `related_records` | 相关的其他记录 | list[str] |  | 其他记录的 id（优先）或 URL；可带 `说明: ` 前缀 |
| `platform_status` | 平台状态 | str |  |  |
| `license` | 许可证 | str |  |  |
| `notes` | 备注 | str |  |  |
| `snapshot_date` | 数据快照日期 | date | 是 |  |
| `manual_fields` | 人工锁定字段 | list[str] |  | 自动采集重跑时不覆盖的字段名，如 [relevance, subfields] |

## 词表

### `relevance`

| 代号 | 含义 |
| --- | --- |
| `core` | 核心 |
| `boundary` | 边缘 |
| `unscreened` | 未筛选 |
| `excluded` | 已排除 |

### `subfields`

| 代号 | 含义 |
| --- | --- |
| `general-logic` | 一般逻辑（命题/一阶/高阶逻辑） |
| `nonclassical-logic` | 非经典逻辑（模态/直觉主义/多值/时序等） |
| `model-theory` | 模型论 |
| `computability` | 可计算性/递归论 |
| `set-theory` | 集合论 |
| `proof-theory` | 证明论 |
| `constructive-math` | 构造数学/反推数学 |
| `algebraic-logic` | 代数逻辑 |
| `nonstandard-analysis` | 非标准模型 |
| `type-theory` | 类型论 |
| `lambda-calculus` | λ演算/组合子逻辑 |
| `hott` | 同伦类型论/单值基础 |
| `categorical-logic` | 范畴逻辑/拓扑斯 |
| `semantics` | 程序语义/域理论 |
| `rewriting` | 重写系统 |
| `complexity` | 计算复杂性/证明复杂性 |
| `philosophical-logic` | 哲学逻辑 |
| `foundations` | 数学基础/形式系统元理论 |
| `other` | 其他 |

### `assistants`

| 代号 | 含义 |
| --- | --- |
| `lean4` | Lean 4 |
| `lean3` | Lean 3 |
| `rocq` | Rocq/Coq |
| `agda` | Agda |
| `isabelle-hol` | Isabelle/HOL |
| `isabelle-zf` | Isabelle/ZF |
| `isabelle` | Isabelle（逻辑未区分） |
| `metamath` | Metamath |
| `mizar` | Mizar |
| `hol-light` | HOL Light |
| `hol4` | HOL4 |
| `arend` | Arend |
| `rzk` | Rzk |
| `cubicaltt` | cubicaltt |
| `redtt` | redtt |
| `cooltt` | cooltt |
| `narya` | Narya |
| `nuprl` | Nuprl |
| `naproche` | Naproche |
| `acl2` | ACL2 |
| `nqthm` | Nqthm（Boyer–Moore） |
| `pvs` | PVS |
| `idris` | Idris |
| `minlog` | Minlog |
| `sat-certificate` | SAT 求解 + 证书（LRAT/DRAT） |
| `other` | 其他 |
| `none` | 无（仅论文/仅文档） |

### `assistant_evidence`

| 代号 | 含义 |
| --- | --- |
| `files` | 代码中有该证明助手的源文件 |
| `library` | 库本身即该证明助手的官方/社区库 |
| `claimed` | 论文或页面声称，未核实代码 |
| `unverified` | 未核实 |

### `artifact_kind`

| 代号 | 含义 |
| --- | --- |
| `repo` | GitHub/GitLab 独立仓库 |
| `repo-subdir` | 大型多成果仓库中的子目录 |
| `library-module` | 大型库中的模块目录 |
| `library-entry` | 库或档案的条目（AFP 条目、Mizar 文章、opam 包等） |
| `arxiv-ancillary` | arXiv 附属文件 |
| `zenodo` | Zenodo 数据/代码包 |
| `platform-hosted` | 平台托管（无独立仓库） |
| `paper-only` | 只有论文或文档，未见代码 |
| `not-found` | 未找到公开代码链接 |

### `ai_involvement`

| 代号 | 含义 |
| --- | --- |
| `human` | 人工完成（未声明使用 AI） |
| `ai-assisted` | AI 辅助（人类主导） |
| `ai-generated` | AI 生成为主 |
| `mixed` | 人机混合（无法区分主次） |
| `unknown` | 未知 |
