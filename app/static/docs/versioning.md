---
title: Database Versioning & Provenance
description: Policy for database versioning and tool provenance.
---

# Database Versioning & Provenance

This policy defines how the BCA database versions its data — the
**database**, the **datasets**, and the **analyses** derived from them — so
that every change is traceable to the exact database snapshot, dataset
version(s), and tools that produced it. It applies to all ingestion, release,
and analysis work on the platform.

## Principles

- **Everything is versioned.** No data change reaches a public snapshot without
  a recorded version entry.
- **Provenance, not storage.** Version records capture *how* a result was
  produced — inputs, tools, parameters, and database snapshot. They do not
  store the output artifact, which is persisted separately as regular data.
- **Records are append-only.** DB, dataset-version, and analysis records are
  immutable once created; changing a result means creating a new version or
  run, never editing an old one.
- **One analysis = one reproducible run.** Every analysis pins a specific
  database snapshot, dataset version(s), tool(s), and parameter set.
- **Datasets carry no tools.** A dataset version does not record which tools
  built it; that provenance lives on the analyses run against it.

## Hierarchy

Versioning operates at three nested levels, unified by a shared **Tool**
catalog:

```text
DBVersion        global change snapshot — tag-style label, e.g. v26.11.25
    |  (populated)
DatasetVersion   per-ingestion — numeric label, e.g. 2.2, linked to a DBVersion
    |  (input to)
Analysis         one run — pins DBVersion + DatasetVersion(s) + Tool(s) + params
Tool catalog     name + version, pipelines; referenced by analyses
```

- **DBVersion** — a row in the global, latest-first change log: the whole
  database state at a point in time, labeled with a tag-style `version`
  (e.g. `v26.11.25`) and/or a git `commit`.
- **DatasetVersion** — a per-dataset ingestion record with its own numeric
  `version` label (e.g. `2.2`) and a link to the DBVersion that populated it.
  Carries no tool list. A **Dataset** is the logical, long-lived dataset
  (per species) with a `release` stage (`private` / `beta` / `public` /
  `deprecated`); its `current_version` is the latest version *object*.
- **Analysis** — a derived run: a set of tools whose output you store. It
  pins the DB snapshot it ran against, the dataset version(s) it consumed,
  the tools that produced it, and the parameters.
- **Tool catalog** — the shared, versioned vocabulary of tools/pipelines
  referenced by analyses. A pipeline is a `Tool` that other `Tool`s point to
  via the self-referential `pipeline` field.

## Rules

### Database version

- **Must** create a new DBVersion before a data change is published, recording
  a tag-style `version` (e.g. `v26.11.25`) and/or a git `commit` (both
  preferred; the DB requires at least one).
- **Must** write a `description` of what changed.
- **Must** treat DBVersion rows as immutable.
- **Should** keep labels on a sortable, tag-like scheme (`vYY.MM.DD`) for
  unambiguous citation.

### Dataset version

- **Must** create a new DatasetVersion on every ingestion/re-processing —
  never overwrite prior version rows.
- **Must** give each DatasetVersion a `version` label and link it to the
  DBVersion that populated it.
- **Must** set the correct `release` stage; retire data with `deprecated`
  rather than deleting history.
- **Must** keep the dataset free of a tool list — do not record ingestion
  tools on the dataset version.
- **Should** put dataset-specific facts in `metadata` and note the change in
  `description`.

### Tool & pipeline

- **Must** reference tools by name **and** version (unique on `(tool,
  version)`); a changed tool version is a new catalog entry, never an edit.
- **Must** record `publication_ids` backing each tool's method.
- **Should** group a workflow's tools under a single pipeline `Tool` so an
  analysis can cite the pipeline.

### Analysis

- **Must** record the `category`, and pin the DBVersion snapshot, the
  DatasetVersion(s) consumed, the Tool(s) that produced it, and the
  parameters (in `metadata`).
- **Must** treat an Analysis as an **immutable run instance**: `dataset_versions`,
  `tools`, `db_version`, and `metadata` are set at run time and never edited
  afterward.
- **Must** create a **new** Analysis when inputs or parameters change (e.g. a
  metacell update producing dataset `2.3`); do **not** point a new dataset
  version at an analysis computed from older data.
- **Should** treat `category` as the coarse stage order (e.g. downstream →
  metacell → the rest in parallel); per-tool ordering is not modeled.

## Traceability

Chain: `Analysis` → (ran on) **DBVersion** snapshot + **DatasetVersion**[] +
**Tool**[] (+ pipeline) + parameters. The output itself is not stored on the
`Analysis` record — it is written to the database as data, and this record is
what traces it back.

Querying "everything for a dataset":

- Analyses for one version: `version.analyses`
- Analyses across all versions:
  `Analysis.objects.filter(dataset_versions__dataset=dataset).distinct()`

Caveats:

- The UI shows the **processing history of the dataset (all versions)**, not
  the exact steps that produced one version in isolation — the model does not
  encode version→version lineage, so a full ancestry of a single version is
  not recomputable from these records alone.
- References must stay null-safe: deleting a Tool/pipeline must not corrupt
  dependent analyses.
- The API should expose this chain (dataset versions expose their `analyses`,
  each exposing `db_version` and `tools`).

## Data model

| Model | Role | Key fields |
| ----- | ---- | ---------- |
| `DBVersion` | Global change log | `version` (tag-style, e.g. `v26.11.25`), `commit` (one of the two required), `description`, `created` |
| `Dataset` | Logical dataset (per species) | `species`, `name`, `release`; property `current_version` (latest `DatasetVersion`) |
| `DatasetVersion` | Per-ingestion provenance | `dataset`, `version` (label, e.g. `2.2`), `db_version`, `description`, `metadata`, `created` |
| `Tool` | Shared versioned tool catalog / pipelines | `tool`, `version`, `url`, `publication_ids`, `description`, `notes`, `pipeline` (unique `tool`+`version`) |
| `Analysis` | A derived analysis run (immutable) | `category`, `metadata` (params), `dataset_versions`, `db_version`, `tools`, `created` |

(`DatasetVersionTool` was removed — dataset versions no longer track tools.)
