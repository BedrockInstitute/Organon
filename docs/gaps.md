# 缺口与待办

上一版交接文档（[`handoff-2026-11-29.md`](handoff-2026-11-29.md)）列出的缺口，以及本次重做后新发现的问题。每项都可以单独认领；完成后在 PR 里勾掉。

## 交接文档中的缺口：处理情况

### 全局

- [ ] **未编译。** 仍然没有跑过 `lake build`、Comparator 或各库构建。建议新增一个“编译结果”字段，在 CI 里对核心 Lean 行跑一轮。
- [x] **未去重。** 已新增 `work_id` 和成果主表 `dist/works.csv`。合并依据：同一论文 ID、同一代码位置、相似标题（编号不同不合并），可用 `merge_works` / `split_works` 人工修正。
- [~] **分类依赖作者自填。** Prove2Me 已人工筛选；Palomar、Lean Pool 的规则没变。大型库目录的子方向由采集代理按目录说明判断，未经专家核对。
- [~] **非 Palomar 仓库取 HEAD。** 传统库多数行只记了分支（`ref`），运行 `lib_dirs` / `afp` / `metamath` 采集器后会补上固定提交。
- [ ] **中文子方向标注未经领域专家核对。**

### Palomar

- [ ] 只取最新版本，没有历史版本和撤回记录。
- [ ] `published_at` 与 PalomarArchive 存档 fork 名还没有拆成单独字段（在“存档或镜像”的记录 JSON 里）。
- [ ] 4 条缺 `formalization.yaml` 的记录，未处理。
- [~] 只挂 cs.LO 的记录，见本次补缺结果（`palomar` 采集器会按 cs.LO 增量拉取，新条目为“未筛选”）。
- [x] 增量更新：`palomar` 采集器加周更 workflow。

### OpenAI math 仓库

- [~] 逻辑相邻家族：见本次补缺结果；`openai_math` 采集器会发现新的家族。
- [ ] 240 号 ZFC 终极范畴性主定理仍未形式化（上游状态，不是本表缺口）。

### Hexagon

- [~] 交接文档点名的 2611.00311、2611.00269、2611.00281 已核对并收录；Cook–Levin（2610.00152）页面只链接 Hexagon 托管的源文件。
- [ ] math.LO 列表第 55–60 篇未读；cs.LO、cs.CC、math.CT 未系统检查。
- [ ] 没有采集 Hexagon 的元信息（文本来源、human understanding 等级、使用工具）。Hexagon 有 JSON API（`/api/v1/works`，规范在 `/api/v1/openapi.json`），`hexagon` 采集器目前走 arXiv 兼容接口，应改用 JSON API 并采集这些字段。

### aiXiv 与 arXiv

- [~] aiXiv cs.LO：96 篇中只读了 32 篇；`aixiv` 采集器会扫全量。
- [x] 旧表 5 条 arXiv 记录把 aiXiv 编号当成了 arXiv 编号（链接指向无关论文），已与真实 arXiv 编号的记录合并；2609.00564（Wallace 问题）的编号仍未核实。
- [~] arXiv 全量：本次按关键词扫了约 400 / 2000 个命中，补了 101 条（合并后 arXiv 来源共 113 条），其中约 78 条只知道论文声称有形式化、没找到代码链接。待办：
  - [ ] 继续翻页（`start=`），补 2022–2025 年的 cs.LO 与 Mizar/Metamath/HOL 关键词；
  - [ ] 对 `artifact_kind = not-found` 的行逐篇读 abs 页、HTML 全文和附属文件找代码；
  - [ ] 这批行的 `summary` 是采集代理的简写，可用 `arxiv` 采集器的原文摘要替换。
- [ ] Grounded Arithmetic 系列（Bryan Ford，Isabelle）仍未找到代码，新增的 2607.25533、2611.00176 同样。
- [ ] Medvedev 逻辑不可判定、density elimination：未找到代码。

### Zenodo

- [ ] 未解压代码包核对内容；未全站搜索。
- [ ] 9 条 Zenodo 记录都没有描述。

### Lean Pool

- [~] 无 MSC 但带逻辑标签的卡片、`candidates/` 目录：见本次补缺结果。
- [ ] 没有读原作者仓库的 `formalization.yaml`。

### Tau Ceti

- [x] 描述列原是统一套话，本次 39 个目录全部补写（见 `data/overrides/summaries-2026-11-29.yaml`）；其中约 15 个读了模块文档并列出主定理名，其余依据文件名。
- [ ] `Logic/` 下只收了 `Propositional`。

### Prove2Me

- [x] 128 个任务人工筛选：核心 61，边缘 48，排除 19（依据标题与领域标签，未逐个打开任务页）。
- [~] 任务链接抽查：打开 70 个，65 个可读、5 个显示“This mission doesn't exist”（多为标题含 LaTeX 或特殊字符，按标题拼链接的规则可能不对，已在 `notes` 标出）。
- [~] 描述：64 个任务已补（核心 56/61，边缘 8/48），见 `data/overrides/summaries-2026-11-29.yaml`。不少任务页显示 PROVED 但 Lean 正文仍有 `sorry`，描述中已注明。其余约 45 个仍无描述。
- [ ] 发起人名字、原始论文、任务类型、Formalpedia 逐条定理仍未采集。

## 新来源的已知不足

| 来源 | 不足 |
| --- | --- |
| Isabelle AFP | 描述是采集代理对摘要的改写，不是原文；`afp` 采集器会换成 AFP 元数据中的原文摘要。“Depends on / Used by” 只部分记录。 |
| Rocq/Coq | opam 包只收了已知或搜到的 13 个，没有按 category 系统扫描（`rocq_opam` 采集器会做）；5 条行的作者信息是凭记忆补的，已在 `notes` 标出（`data/overrides/verification-flags.yaml`）。没找到 Rocq 中的力迫法、CH 独立性、切消、Kripke 完全性开发。 |
| Mathlib | 大目录列表被截断，`file_counts` 只覆盖小目录；部分小文件的描述依据文件名。 |
| Lean 生态 | FormalizedFormalLogic 组织 28 个仓库只看了 10 个；Foundation 的模态逻辑部分没有单独成行；formal-conjectures 只有一行仓库级记录，没有按问题拆。 |
| agda-cubical / 1Lab / Coq-HoTT / UniMath | 多数行只看了目录列表，没有打开源文件，描述依据目录和文件名（`notes` 中有说明）。 |
| TypeTopology / agda-unimath | 约 15 个 TypeTopology 目录只有一句话描述；agda-unimath `foundation` 只看了文档索引的前 306 项。 |
| 其他类型论库 | 没找到：HoTT book 的 Coq 引导代码、Agda 中的 Aczel 集合模型、类型论中的 Con(ZF)、System F 参数性、mini-TT、Lean 4 的 MLTT 元理论。`agda/cubical`、`the1lab/1lab` 在本来源和各自来源中各有一行。 |
| GitHub 搜索 | 120 个仓库来自一轮人工筛选（核心 97、边缘 23）；未认证搜索被限速，Arend、`intuitionistic-logic`、`logical-relations`、`normalization` 等 topic 以及 Rocq/Isabelle/Metamath 的搜索覆盖不足，`github_search` 采集器在 Actions 里带 token 会全量补上。约 26 个类型论仓库只看了仓库描述、没读 README（`notes` 中标 readme=False）。`sorry` 状态大多未核实。GitHub 常把证明仓库的主语言识别错（如 Agda 显示为 Python），采集器已改为同时看 topic。 |
| DeepMind formal-papers | 1086 篇论文按 arXiv 分类（math.LO / cs.LO）机械选取，子领域按标题与摘要关键词自动归类，未逐篇核对；目录只给主分类，交叉分类来自 arXiv API。其他分类中只交叉到 math.GN、math.CO 等而未列入 math.LO 的集合论论文只人工挑了 5 篇，采集器不会自动发现这类论文。站点 `is_disproof` 标记覆盖约 74% 的论文，与公开报道的约 4% 不符，含义未核实，只原样记入 `notes`。论文记录未固定提交号（年份仓库频繁由 Copybara 导入）。 |
| 2026-12 批量筛选 | 1673 条待筛记录由 34 个 AI 代理分批判断（`data/overrides/screening-2026-12.yaml`），人工只抽查了约 50 条：核心 509、边缘 618、排除 543、仍待筛 3。依据多为仓库描述或论文摘要，129 条仅凭标题，读了 README/页面的约 226 条；部分代理取不到 GitHub 页面。68 条在 `subfield_note` 以 `quality:` 标出质量存疑（自创体系、夸大宣传等）。核心与边缘的界线按 `schema/vocab.yaml`，边缘偏宽。 |
| 发布日期 | `published_date` 只有 arXiv、aiXiv、Hexagon、Palomar、GitHub 搜索这五个来源由采集器填写（2026-12-10 起）。Palomar 已从记录 ID 补齐；其余四个来源的旧记录要等下一次每周运行才补上：arXiv 按 ID 回查，aiXiv、Hexagon 全量重扫，GitHub 搜索只补仍能被搜索命中的仓库。DeepMind、各库目录、AFP、Rocq 等没有这个日期，`dist/STATS.md` 的"近 7 天发布"不含它们。 |
| Metamath | 目录页不显示定理数，`size_note` 基本为空（`metamath` 采集器会按章节统计 `$p`/`$a` 数）；mathbox 只读到约 21.53 节，Jim Kingdon 及之后的 mathbox 未覆盖；未专门查 Löb 定理。iset.mm、nf.mm、hol.mm、ql.mm 的仓库路径未核实。 |
| Mizar | 没有 MSC；`https://github.com/MizarProject/mml` 与“MML current”未核实；约 20 条描述只是对标题的解释；2002 年后的文章没有期刊信息；未见到标题的文章（如 CLASSES、GTARSKI、BVFUNC_4 之后）未收。 |
| HOL 系 | HOL Light `fol.ml` 只读到约 1000 行，紧致性和 Craig 插值可能在后面；`godel.ml` 只有第一不完全性；HOL4 与 Naproche 的描述依据目录名和 README；Candle 仓库页面没打开；ACL2 books、Nuprl、PVS、HOL4 的 ZFC 内容未收。Shankar 的 Nqthm 证明没有找到代码链接。 |

## 建议的下一步

1. 在能访问外网的机器上跑一次 `python -m mlf collect --all`，补齐固定提交、文件数和 AFP 原文摘要，再人工过一遍新增的 `unscreened` 行。
2. 对“核心”Lean 行做编译检查，新增“编译结果”字段。
3. arXiv `not-found` 行逐篇找代码。
4. 请领域专家抽查子方向标注，特别是大型库目录行。

## Saarland 编程系统组出版物（2026-11-30 核对）

对照 <https://www.ps.uni-saarland.de/Publications/list/all.html>：该页只列到 2023 年，且抓取被截断，2001 年以前和页尾约 58k 字符未读。约 42 篇带机械化证明的逻辑论文中，多数已被 coq-library-undecidability / coq-synthetic-computability / coq-library-fol / comp-dec-modal 等库行覆盖（已补参考文献）；新增 10 条独立开发（GCH→AC、直觉主义认知逻辑、back-and-forth、S1S、遗传有限集、超限构造、System F 与 λ2 等）。待核对：
- [ ] 2024 年以后的出版物（该页没有）；
- [ ] Schäfer、Kaiser 博士论文与 Kaiser 硕士论文（Coq 中的集合论构造）、Abella/Beluga 开发、Gäher–Kunze Cook–Levin（可能在 `uds-psl/coq-library-complexity`）、`uds-psl/churchs-thesis-coq`；
- [ ] 形式化列表第 4 页（Heyting 代数与 Kripke 模型等）。
