# Organon: a reference list of formalizations in mathematical logic

**English** | [中文](README.zh-CN.md)

Organon collects **existing formalizations of results in mathematical logic** and serves as a reference list for future formalization work. Before you formalize a result in logic, look here to find out:

- whether someone has done it already, and in which proof assistant;
- where the code is (pinned to a commit or release where possible);
- how far it goes: the main theorem names, the axioms used, and how the formal statement differs from the original;
- which libraries it depends on and what can be reused.

Coverage follows MSC2020 class 03 and extends to type theory and univalent foundations: model theory, set theory, computability and recursion theory, proof theory, general and non-classical logic, algebraic logic, λ-calculus, type theory, homotopy type theory, constructive mathematics. Logic-adjacent work such as rewriting, programming-language semantics and proof complexity is kept as *boundary*.

Sources come in two groups:

- **AI-era formalization platforms** that grew fast in 2026: Palomar, Hexagon, aiXiv, Prove2Me, Lean Pool, Tau Ceti and the OpenAI math repository.
- **Established libraries and archives:** Mathlib, the Isabelle Archive of Formal Proofs, the Rocq/Coq ecosystem, the Agda ecosystem (TypeTopology, agda-unimath, Cubical Agda, 1Lab), Coq-HoTT, UniMath, Metamath, Mizar and the HOL family.

Annotations such as subfield notes are partly in Chinese; field names, codes and most summaries are in English.

## Quick start

Download the generated tables:

| File | Contents |
| --- | --- |
| [`dist/math_logic_formalizations.en.csv`](dist/math_logic_formalizations.en.csv) | Main table with English field names and raw codes; best for scripts |
| [`dist/math_logic_formalizations.csv`](dist/math_logic_formalizations.csv) | The same table with Chinese headers and labels (UTF-8 with BOM, opens directly in Excel) |
| [`dist/works.csv`](dist/works.csv) | One row per mathematical result, merging the records for that result across sources |
| [`dist/records.jsonl`](dist/records.jsonl) | All records as JSON Lines |
| [`dist/build_envs.csv`](dist/build_envs.csv) | Build environments of Lean projects (toolchain, Mathlib revision, all dependencies) |
| [`dist/STATS.md`](dist/STATS.md) | Counts by source, subfield, proof assistant and artifact kind |

Columns and code lists are documented in [`docs/columns.md`](docs/columns.md). Examples:

```python
import pandas as pd
df = pd.read_csv("dist/math_logic_formalizations.en.csv")
# core set-theory work, grouped by proof assistant
st = df[df.relevance.eq("core") & df.subfields.str.contains("set-theory", na=False)]
print(st.groupby("assistants").size())
# existing formalizations that mention forcing
print(df[df.summary.str.contains("forcing", case=False, na=False)][["title", "assistants", "code_url"]])
```

```sh
# without Python, using DuckDB
duckdb -c "select title, assistants, code_url from 'dist/math_logic_formalizations.en.csv'
           where relevance = 'core' and subfields like '%model-theory%'"
```

## Coverage

<!-- stats:start -->
Snapshot: 2026-12-21. **4488** records, merged into **4324** works (141 cross-source duplicate groups).

Relevance: core 1985, boundary 1564, unscreened 276, excluded 663

| Source | Kind | Records | Core | Boundary | Unscreened | Excluded | Main proof assistants |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Palomar](https://palomar-registry.org) | platform | 262 | 145 | 24 | 43 | 50 | Lean 4, Metamath |
| [Hexagon](https://hexagonmath.org) | platform | 171 | 28 | 24 | 45 | 74 | Lean 4, Agda |
| [aiXiv](https://aixiv.online) | archive | 206 | 78 | 54 | 29 | 45 | Lean 4, Isabelle (logic unspecified) |
| [arXiv](https://arxiv.org) | archive | 228 | 77 | 70 | 39 | 42 | Lean 4, Agda |
| [Zenodo](https://zenodo.org) | archive | 9 | 4 | 5 | 0 | 0 | Lean 4, Rocq/Coq |
| [OpenAI math repository](https://github.com/openai/math) | repo | 31 | 8 | 10 | 0 | 13 | Lean 4 |
| [Lean Pool](https://github.com/LeanPool/lean-pool) | repo | 89 | 53 | 27 | 3 | 6 | Lean 4 |
| [Tau Ceti](https://github.com/TauCetiProject/TauCeti) | library | 58 | 49 | 4 | 1 | 4 | Lean 4 |
| [Prove2Me](https://prove2.me) | platform | 128 | 61 | 48 | 0 | 19 | Lean 4 |
| [DeepMind formal-papers](https://github.com/google-deepmind/formal-papers) | repo | 1121 | 432 | 626 | 0 | 63 | Lean 4 |
| [postcutoff / ai-math-catalogue](https://github.com/icyklop/ai-math-catalogue) | catalogue | 1 | 1 | 0 | 0 | 0 | Lean 4 |
| [GitHub search](https://github.com/search) | catalogue | 1279 | 483 | 375 | 116 | 305 | Lean 4, Agda |
| [Googology search](https://googology.fandom.com) | catalogue | 97 | 53 | 44 | 0 | 0 | Lean 4, Rocq/Coq |
| [Mathlib](https://github.com/leanprover-community/mathlib4) | library | 61 | 49 | 12 | 0 | 0 | Lean 4 |
| [Other Lean libraries](https://reservoir.lean-lang.org) | library | 51 | 37 | 14 | 0 | 0 | Lean 4, Lean 3 |
| [TypeTopology](https://github.com/martinescardo/TypeTopology) | library | 62 | 21 | 27 | 0 | 14 | Agda |
| [agda-unimath](https://github.com/UniMath/agda-unimath) | library | 41 | 8 | 14 | 0 | 19 | Agda |
| [Cubical Agda library (agda/cubical)](https://github.com/agda/cubical) | library | 42 | 19 | 22 | 0 | 1 | Agda |
| [1Lab](https://github.com/the1lab/1lab) | library | 27 | 12 | 15 | 0 | 0 | Agda |
| [Coq-HoTT library](https://github.com/HoTT/Coq-HoTT) | library | 26 | 13 | 13 | 0 | 0 | Rocq/Coq |
| [UniMath](https://github.com/UniMath/UniMath) | library | 24 | 7 | 13 | 0 | 4 | Rocq/Coq |
| [Other type theory / HoTT libraries](https://github.com/HoTT) | library | 14 | 13 | 1 | 0 | 0 | Agda, Lean 4 |
| [Rocq/Coq ecosystem](https://github.com/rocq-prover/opam) | library | 143 | 103 | 40 | 0 | 0 | Rocq/Coq |
| [Archive of Formal Proofs (Isabelle)](https://www.isa-afp.org) | library | 188 | 114 | 70 | 0 | 4 | Isabelle/HOL, Isabelle/ZF |
| [Metamath](https://us.metamath.org) | library | 38 | 33 | 5 | 0 | 0 | Metamath |
| [Mizar Mathematical Library (MML)](https://mizar.uwb.edu.pl) | library | 75 | 70 | 5 | 0 | 0 | Mizar |
| [HOL family (HOL Light, HOL4, ...)](https://github.com/jrh13/hol-light) | library | 16 | 14 | 2 | 0 | 0 | HOL Light, HOL4 |
<!-- stats:end -->

Full statistics: [`dist/STATS.md`](dist/STATS.md). Known gaps and to-dos: [`docs/gaps.md`](docs/gaps.md).

## Data model

`data/` is the source of truth; `dist/` is generated.

```
data/
  sources.yaml            source registry: entry point, granularity, collection method, update cadence
  records/<source>.jsonl  records, one JSON object per line; fields in schema/fields.yaml
  build_envs.jsonl        build environments: <repo>@<commit> → toolchain and dependencies
  overrides/*.yaml        manual curation: relevance screening, work merges/splits; applied fields are locked
schema/
  fields.yaml             field definitions (key, Chinese column name, type, required, description)
  vocab.yaml              controlled vocabularies (relevance, subfield, proof assistant, artifact kind, AI involvement)
```

Compared with the original single 37-column CSV ([`legacy/math_logic_formalizations.v1.csv`](legacy/math_logic_formalizations.v1.csv)):

- **One file per source, one record per line.** Multi-valued fields are real lists, and git diffs show exactly which record changed.
- **Controlled vocabularies.** Relevance, subfield, proof assistant, artifact kind and AI involvement are codes; free text goes into the `*_note` columns.
- **Large repeated fields split out.** Dependency lists, which reached 3.7 KB per cell in the old table, now live in `build_envs.jsonl`; references are structured objects.
- **New columns:** `work_id` (cross-source work ID), `year`, `tags`, `ref` (branch or release when no commit is pinned), `assistant_evidence` (code seen vs. claimed in a paper), `ai_involvement`, `license` and `manual_fields` (fields locked by curation).
- **Validation.** `python -m mlf validate` checks required fields, types, vocabularies, URLs, commit hashes and ID uniqueness; CI runs it on every push.

## Updating the data

Requires Python 3.11+ and `pip install -r requirements.txt`.

```sh
python -m mlf validate              # validate
python -m mlf collect --list        # list automatic collectors
python -m mlf collect arxiv palomar # run some collectors (needs network access)
python -m mlf apply-overrides       # apply manual curation from data/overrides
python -m mlf works                 # recompute cross-source work IDs
python -m mlf build                 # regenerate dist/, docs/columns.md and the README statistics
```

**Automatic collection.** Fast-moving sources have collectors in `mlf/collectors/`. The [`update.yml`](.github/workflows/update.yml) workflow runs them every Monday and opens a pull request for human review. Newly found items are always marked `unscreened`, so a person decides their relevance.

| Collector | Source | What it does |
| --- | --- | --- |
| `arxiv` | arXiv | math.LO / cs.LO papers from the last 14 days that mention a proof assistant; adds only, never edits |
| `palomar` | Palomar | incremental registrations by MSC 03 and math.LO / cs.LO |
| `aixiv` | aiXiv | math.LO / cs.LO papers with code links |
| `hexagon` | Hexagon | experimental; arXiv-compatible endpoint |
| `openai_math` | OpenAI math | re-pins commits, flags new logic-related result families |
| `leanpool` | Lean Pool | project cards filtered by MSC and tags |
| `lib_dirs` | Mathlib, Tau Ceti, TypeTopology, agda-unimath, Cubical Agda, 1Lab, Coq-HoTT, UniMath | refreshes commits and file counts per directory; finds new directories |
| `afp` | Isabelle AFP | every entry under the Logic topics, from AFP metadata |
| `rocq_opam` | Rocq opam repository | packages whose category tags concern logic |
| `metamath` | Metamath set.mm | refreshes per-section theorem counts |
| `github_search` | GitHub search | repositories with logic topics (set-theory, model-theory, homotopy-type-theory, …) in Lean / Agda / Rocq / Isabelle that are not yet in the list |
| `deepmind_formal_papers` | DeepMind formal-papers | new papers in the site catalog whose arXiv classes include math.LO / cs.LO (categories cached in `data/cache/`, so only new ids hit arXiv); relevance is set by the classification rule, not left `unscreened`; refreshes per-paper statistics and flags papers that left the catalog |

**Manual collection.** Sources without a collector (Mizar, the HOL family, Zenodo, Prove2Me, …) are curated by hand following [`docs/manual-collection.md`](docs/manual-collection.md).

**Curation.** Do not edit fields that collectors overwrite. Write a YAML file in `data/overrides/` and run `apply-overrides`; the fields it sets are added to the record's `manual_fields` and collectors leave them alone.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for details (in Chinese).

## Known limitations

- **Nothing has been compiled.** No `lake build`, Comparator run or library build has been done; `sorry` counts are mostly self-reported.
- **Classifications may be wrong.** They rely on authors' MSC codes, arXiv categories and platform tags. Subfields and summaries of library directories were written from directory documentation by people or AI agents and have not been checked one by one by domain experts.
- **Snapshots go stale.** Many library rows record only a branch (`ref`), not a pinned commit; running the `lib_dirs` collector fills in commits.
- **Deduplication is heuristic.** Works are merged by shared paper IDs, code locations and similar titles; fix mistakes with `merge_works` / `split_works`.

## License

- Data (`data/`, `dist/`): [CC BY 4.0](LICENSE-DATA). Quoted abstracts and descriptions remain with their original authors and platforms.
- Code (`mlf/`, `tests/`): [MIT](LICENSE).

## Citation

See [`CITATION.cff`](CITATION.cff).
