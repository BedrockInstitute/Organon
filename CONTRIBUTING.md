# 参与贡献

欢迎补充记录、修正分类、增加采集器。目标始终是：**让以后形式化数理逻辑结果的人更快找到可复用的前人工作。**

## 补一条或一批记录

1. 读 [`docs/manual-collection.md`](docs/manual-collection.md)（粒度、字段规则、不编造原则）。
2. 在 `data/records/<source>.jsonl` 追加记录；新来源先在 [`data/sources.yaml`](data/sources.yaml) 登记 slug。
3. 运行：
   ```sh
   pip install -r requirements.txt
   python -m mlf validate
   python -m mlf works && python -m mlf build
   ```
4. 提交 `data/` 与重新生成的 `dist/`、`README.md`，开 Pull Request。CI 会检查校验通过且生成文件是最新的。

## 修正已有记录

- 采集器会刷新的字段（提交号、文件数、平台元数据）不要直接改；在 `data/overrides/` 新建或修改 YAML（格式见 [`mlf/overrides.py`](mlf/overrides.py)），运行 `python -m mlf apply-overrides`。被修订的字段会锁定，采集器以后不再覆盖。
- 手工采集的来源（`collector: manual`）可以直接改 JSONL。
- 两条记录是同一成果却没有合并，或被误合并：在 overrides YAML 里用 `merge_works` / `split_works`。

## 新增采集器

在 `mlf/collectors/` 新建模块，提供 `SOURCES`、`MODE`（`replace` 或 `update`）、可选的 `REFRESH_FIELDS` 和 `collect(ctx)`，并加入 `mlf/collectors/__init__.py` 的 `COLLECTORS`。约定：

- 新发现的条目标 `relevance: unscreened`，由人来判断；
- 增量来源用 `update` 模式加小的 `REFRESH_FIELDS`，不要覆盖人工写的描述；
- 只用标准库加 PyYAML；网络请求走 `ctx.get` / `ctx.get_json` / `ctx.clone`；
- 在 `tests/` 里加一个不需要网络的解析测试（用小样本）。

## 词表

新增子方向、证明助手等取值，改 [`schema/vocab.yaml`](schema/vocab.yaml) 并在 PR 里说明理由。字段增删改 [`schema/fields.yaml`](schema/fields.yaml)，然后 `python -m mlf docs`。
