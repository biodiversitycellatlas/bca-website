---
title: Versioning & Provenance
description: Policy for database, dataset, and analysis versioning and tool provenance.
---

# Versioning & Provenance Policy

## Purpose & scope

This policy defines how the BioCell Atlas website records and links the three
layers of data it serves — the **database**, the **datasets**, and the
**analyses** derived from them — so that any result a user sees can be traced
back to the exact database snapshot, dataset version(s), tools, and parameters
that produced it. It applies to all ingestion, release, and analysis work that
lands in the platform.

## Core principles

- **Everything is versioned.** No data change reaches a public snapshot without
  a recorded version entry.
- **Provenance, not storage.** The versioning records capture *how* a result
  was produced — the inputs, tools, parameters, and database snapshot — the
  provenance. They do **not** store the output artifact; that is persisted
  separately as regular data.
- **Records are append-only.** Database, dataset-version, and analysis records
  are immutable once created; to change a result you create a new
  version/run, you never edit an old one.
- **One analysis = one reproducible run.** Every analysis is pinned to a
  specific database snapshot, dataset version(s), tool(s), and parameter set.
- **Datasets carry no tools.** A dataset version does not store which tools
  built it; that provenance lives on the **analyses** run against it.

## The versioning hierarchy

Versioning operates at three nested levels, unified by a shared **Tool**
catalog:

```text
Database Version (DBVersion)   global change snapshot — tag-style label, e.g. v26.11.25
        |  (populated)
Dataset Version                per ingestion — numeric label, e.g. 2.2, tied to a DBVersion
        |  (input to)                       \
Analysis (a run)           <- produced by --- Tool catalog (name + version, pipelines)
   pins: db_version + dataset_versions + tools + params
```

- **Database version (DBVersion):** the global change log; a single,
  time-ordered record of the whole database state, labeled with a **tag-style**
  version (e.g. `v26.11.25`) and/or a git commit.
- **Dataset version (DatasetVersion):** per-dataset ingestion record, carrying
  its own **numeric label** (e.g. `2.2`) and a link to the DBVersion that
  populated it. It has **no tool list** of its own.
- **Analysis:** a derived result — a (conceptually ordered) **set of tools**
  whose output you store. It pins the DB snapshot, the dataset version(s) it
  consumed, the tools that produced it, and the parameters.
- **Tool catalog:** the shared, versioned vocabulary of tools/pipelines,
  referenced by analyses.

## Database versioning

A **DBVersion** is a row in the global "Database Version Log," ordered
latest-first.

**Rules**

- **Must** create a new DBVersion before a data change is published, recording
  **either** a tag-style `version` label (e.g. `v26.11.25`) **or** a git
  `commit` (both preferred; the DB requires at least one).
- **Must** write a `description` of what changed.
- **Must** treat DBVersion rows as immutable.
- **Should** keep labels on a sortable, tag-like scheme (`vYY.MM.DD`) for
  unambiguous citation.

## Dataset versioning

A **Dataset** is the logical, long-lived dataset (per species) with a release
stage (`private` / `beta` / `public` / `deprecated`). Each ingestion creates a
new **DatasetVersion** carrying a human-readable `version` label (e.g. `2.2`)
and the DBVersion it was populated from. `Dataset.current_version` is the most
recent version (note: this is the *latest version object*, not a version
string).

**Rules**

- **Must** create a new DatasetVersion on every ingestion/re-processing — never
  overwrite prior version rows.
- **Must** give each DatasetVersion a `version` label and link it to the
  **DBVersion** that populated it.
- **Must** set the correct `release` stage; retire data with `deprecated`
  rather than deleting history.
- **Must** keep the dataset free of a tool list — do not record ingestion tools
  on the dataset version.
- **Should** put dataset-specific facts in `metadata` and note the change in
  `description`.

## Tool & pipeline provenance

The **Tool** catalog is the shared, versioned vocabulary. A pipeline is a
`Tool` that other `Tool`s point to via the self-referential `pipeline` field.

**Rules**

- **Must** reference tools by name **and** version (unique on `(tool,
  version)`); a changed tool version is a new catalog entry, never an edit.
- **Must** record `publication_ids` backing each tool's method.
- **Should** group a workflow's tools under a single pipeline `Tool` so an
  analysis can cite the pipeline.

## Analysis versioning

An **Analysis** is a derived run (orthology, phylogeny, cross-species, gene
modules, expression conservation, metacell similarity, other). It records the
provenance of "a set of tools → a stored output": the tools, inputs, and
parameters that produced it. The output itself is not stored on the `Analysis`
record — it is written to the database as data, and this record is what lets
you trace it back.

**Rules**

- **Must** record the `category`.
- **Must** pin the **DBVersion** snapshot it ran against, the
  **DatasetVersion(s)** it consumed, the **Tool(s)** that produced it, and the
  parameters in `metadata`.
- **Must** treat an Analysis as an **immutable run instance**: its
  `dataset_versions`, `tools`, `db_version`, and `metadata` are **set at run
  time and never edited afterward**.
- **Must** create a **new** Analysis when inputs or parameters change (e.g. a
  metacell update producing dataset `2.3`); do **not** point a new dataset
  version at an analysis that was computed from older data.
- **Should** treat the `category` as the coarse stage order (e.g. downstream →
  metacell → the rest in parallel); per-tool ordering is not modeled.

## Processing history & traceability

Traceability chain:
`Analysis` → (ran on) **DBVersion** snapshot + **DatasetVersion**[] +
**Tool**[] (+ pipeline) + parameters.

Querying "everything for a dataset":

- Analyses for one version: `version.analyses`
- Analyses across all versions:
  `Analysis.objects.filter(dataset_versions__dataset=dataset).distinct()`

**Rules / caveat**

- **Must** state plainly that the UI shows the **processing history of the
  dataset (all versions)**, not "the exact set of steps that produced version X
  in isolation" — the model does not encode version→version lineage, so a full
  ancestry of one version is not recomputable from these records alone.
- **Must** keep references null-safe (deleting a Tool/pipeline must not corrupt
  dependent analyses).
- **Should** expose this chain through the API (dataset versions expose their
  `analyses`, each exposing `db_version` and `tools`).

## Data model reference

| Model | Role | Key fields |
| ----- | ---- | ---------- |
| `DBVersion` | Global change log | `version` (tag-style, e.g. `v26.11.25`), `commit` (one of the two required), `description`, `created` |
| `Dataset` | Logical dataset (per species) | `species`, `name`, `release`; property `current_version` (latest `DatasetVersion`) |
| `DatasetVersion` | Per-ingestion provenance | `dataset`, `version` (label, e.g. `2.2`), `db_version`, `description`, `metadata`, `created` |
| `Tool` | Shared versioned tool catalog / pipelines | `tool`, `version`, `url`, `publication_ids`, `description`, `notes`, `pipeline` (unique `tool`+`version`) |
| `Analysis` | A derived analysis run (immutable) | `category`, `metadata` (params), `dataset_versions`, `db_version`, `tools`, `created` |

(`DatasetVersionTool` was removed — dataset versions no longer track tools.)

## Compliance checklist

- **Database:** new DBVersion for the change? tag or commit present?
  `description` written?
- **Dataset:** new DatasetVersion per ingestion? `version` label + `db_version`
  link set? `release` correct? no tool list on the version?
- **Tool:** referenced by name+version? publications linked? pipeline grouping
  set where applicable?
- **Analysis:** category + parameters stored? pinned to a DBVersion snapshot,
  dataset versions, and tools? immutable (new run on change, no retro-linking)?
