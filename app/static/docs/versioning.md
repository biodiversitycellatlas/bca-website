---
title: Database Versioning & Provenance
description: Policy for database versioning and tool provenance.
---

# Database Versioning & Provenance

This policy defines how the BCA database versions its data, so that every
change is traceable to the exact database snapshot, dataset versions, and
tools that produced it.

## Principles

- **All data changes are recorded and versioned.**
- Version records capture *how* a result was produced — inputs, tools,
  parameters, and database snapshot. Only the most recent output artefact
  persists in the database. All previous changes shall be archived in
  public repositories (such as Zenodo).
- **One analysis means one reproducible run, script or pipeline.**
  Every analysis pins a specific database snapshot, dataset versions, tools,
  and parameter set.
- **Old entries are not edited.** Database, dataset version, analysis and tool
  records are immutable once a new database version is created; changing a
  result means creating a new entry, never rewriting an old one.

## Data models

| Model | Role | Description |
| ----- | ---- | ----------- |
| `DBVersion` | Global change snapshot (e.g. `v26.11.25`) | Contains a `description` of changes and an associated git commit where the database version was in a working state. |
| `DatasetVersion` | Per-ingestion snapshot (e.g. `2.2`) | Linked to a `DBVersion`. A new version per dataset ingestion, with a `release` stage (`private` / `beta` / `public` / `deprecated`). |
| `Analysis` | One run of a command, script or pipeline | Records the `category` (e.g. orthology, phylogeny, metacell similarity), pins snapshot, dataset versions, tools, and parameters at run time. New analysis should be new entries. |
| `Tool` | Versioned tool, script or pipeline | Referenced by analyses by name and version (a new version is a new entry); a workflow's tools can group under a single tool (pipeline). |
