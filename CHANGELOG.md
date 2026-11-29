# 更新记录

## 2.1.0 — 2026-11-30

- README 默认英文（`README.md`），中文版移到 `README.zh-CN.md`；构建同时更新两份统计。
- 新增 lanxinge/YesMetaZFC、lanxinge/MylargeCardinals。
- 新来源 `github-search`：GitHub 搜索采集器（逻辑 topic × 证明助手语言，周更），并人工筛选补入一批仓库。

## 2.0.0 — 2026-11-29

数据格式与仓库结构重做，覆盖面从“2026 年 AI 参与的 Lean 工作”扩展到主要证明助手的传统库。

**格式**
- 单张 37 列 CSV（`legacy/math_logic_formalizations.v1.csv`）迁移为按来源拆分的 JSON Lines（`data/records/*.jsonl`），配字段定义 `schema/fields.yaml` 与受控词表 `schema/vocab.yaml`。迁移脚本见 `mlf/migrate_legacy.py`。
- 依赖列表拆到 `data/build_envs.jsonl`；参考文献结构化；相关度、子方向、证明助手、代码形式、AI 参与改用词表代号。
- 新增列：`work_id`、`year`、`tags`、`ref`、`assistant_evidence`、`ai_involvement`、`license`、`manual_fields` 等。
- `dist/` 由 `python -m mlf build` 生成：中文表头 CSV、英文表头 CSV、合并 JSONL、成果主表、构建环境表、统计。

**补缺**
- Prove2Me 128 个任务完成人工相关度筛选（`data/overrides/prove2me-screening.yaml`）。
- 跨来源去重：新增成果主表 `dist/works.csv`；标题相似但编号不同的结果（如 207 / 209 状态图灵机）不再误合。
- arXiv（math.LO / cs.LO 中提到证明助手的论文）、Hexagon、aiXiv 补充记录。
- 旧表 arXiv 记录的 ID 规范化（`arxiv:<编号>`）；5 条把 aiXiv 编号误作 arXiv 编号的记录已改正并合并。
- Palomar：补 4 条 cs.LO 记录（Squier 定理、decreasing diagrams 等），为全部记录补 `published_at` 与 PalomarArchive 存档 fork。
- OpenAI math：补 6 个逻辑相邻家族（235、376、206、250、297、323）。
- Lean Pool：补 6 张无 MSC 03 但内容属逻辑的卡片与 26 个 `candidates/` 候选项目。
- Tau Ceti 39 个目录、Prove2Me 64 个任务补写描述；Prove2Me 链接抽查 70 个，5 个失效。

**新来源**
- Isabelle AFP（Logic 主题全部子主题与 λ 演算）、Rocq/Coq 生态（不可判定性库、合成可计算性、FOL 库、hydra-battles、MetaRocq、opam 包等）、Mathlib、Lean 生态（FormalizedFormalLogic、CSLib、Flypitch 等）、TypeTopology、agda-unimath、Cubical Agda、1Lab、Coq-HoTT、UniMath、其他类型论库（HoTT-Agda、Rzk、Arend、cubicaltt/redtt/cooltt、Narya、Lean4Lean 等）、Metamath、Mizar MML、HOL 系。

**自动化**
- `mlf/collectors/`：arXiv、aiXiv、Hexagon（实验性）、Palomar、OpenAI math、Lean Pool、大型库目录、AFP、Rocq opam、Metamath 采集器。
- GitHub Actions：`ci.yml` 校验与生成文件一致性；`update.yml` 每周运行采集器并开 PR。

## 1.0.0 — 2026-11-29

首版：`math_logic_formalizations.csv`，345 行，37 列，见 `docs/handoff-2026-11-29.md`。
