---
title: Database Versioning & Provenance
linkTitle: Database Versioning
description: Policy for database versioning and tool provenance.
---

This policy establishes a framework for maintaining and expanding the
BCA database, ensuring that datasets remain accessible, reproducible,
traceable, and up to date.

The database should accommodate:

- Reprocessing of existing datasets as analytical methods and reference
  resources evolve.
- Integration of new datasets from ongoing and future studies.
- Incorporation of publicly available raw data from external repositories.
- Tracking of software, pipelines, reference genomes, and other tools used
  to generate atlas data.
- Management of datasets processed using different versions of analytical
  workflows within the same database release.

## Principles

- **All data changes are recorded and versioned.** Version records capture
  _how_ a result was produced: inputs, tools, parameters, and database
  snapshot. Only the most recent output artefact persists in the database.
- **One analysis means one reproducible run, script or pipeline.**
  Every analysis pins a specific database snapshot, dataset versions, tools,
  and parameter set.
- **Old entries are not edited.** Database, dataset version, analysis and tool
  records are immutable once a new database version is created; changing a
  result means creating a new entry, never rewriting an old one.
- **Every database version can be explored.** The Docker Compose stack
  associated with any database version can be downloaded and run locally to
  obtain a snapshot of the website and its database at that point in time.
- **Dataset versioning, processing provenance, and release versioning are
  independent but interconnected.**

Where possible, processing environments should be containerised and
workflows kept in version-controlled repositories for reproducibility.

## Dataset lifecycle

Each dataset has an independent lifecycle, moving through the `release`
stages `private` → `beta` → `public` → `deprecated`. A dataset is retired
with `deprecated`; its history and provenance are retained, never deleted.

Dataset updates can include:

- **New datasets:** Newly generated or externally sourced data integrated
  into the atlas.
- **Reprocessed datasets:** Existing datasets reanalysed using updated
  pipelines, software, reference genomes, or annotation resources.
- **Corrected datasets:** Updates resulting from corrections to metadata,
  sample annotations, quality control, or other errors.
- **Deprecated datasets:** Datasets removed from active atlas releases
  while retaining their historical records and provenance.

## Data sources

- Internally generated datasets (consortium members, collaborating
  laboratories).
- Public raw sequencing data (e.g. NCBI SRA, ENA, GEO).
- Public processed datasets, where their processing history and limitations
  are documented.

For externally sourced datasets, record the source repository, accession
identifiers, publication, download date, and any data-use restrictions.

## Versioning

A release is a snapshot of the database listing the exact dataset versions
it contains, as well as its past versions, each with a description of the
changes. The BCA database is maintained as a continuously evolving resource,
and its architecture allows individual datasets and analyses to evolve
independently. This is especially important when registering cross-species
analyses, which can be updated independently of the datasets.

Releases are currently created manually: after a set of changes lands in the
database, a maintainer adds a new `DBVersion` entry with its description and
the Git commit at which the database was in a working state. This makes it
possible to link versions between the database and the data portal for
archiving.

### Data models

| Model            | Role                                     | Description                                                                                                                                                                     |
| ---------------- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `DBVersion`      | Release (e.g. `v26.11.25`)               | Global change snapshot that contains a `description` of changes and an associated Git commit where the database version was in a working state.                                 |
| `DatasetVersion` | Per-ingestion snapshot (e.g. `2.2`)      | Linked to a `DBVersion`. A new version per dataset ingestion.                                                                                                                   |
| `Analysis`       | One run of a command, script or pipeline | Records the `category` (e.g. orthology, phylogeny, metacell similarity), pins snapshot, dataset versions, tools, and parameters at runtime. New analysis should be new entries. |
| `Tool`           | Versioned tool, script or pipeline       | Referenced by analyses by name and version (a new version is a new entry); a workflow's tools can group under a single tool (pipeline).                                         |

```mermaid
erDiagram
    DBVersion {
        version string
        description text
        commit string
        created datetime
    }
    Dataset {
        species Species
        name string
        description text
        release string
    }
    DatasetVersion {
        version string
        description text
        metadata json
        db_version DBVersion
    }
    Analysis {
        category string
        description text
        metadata json
        dataset_versions DatasetVersion
        db_version DBVersion
    }
    Tool {
        tool string
        version string
        url url
        pipeline Tool
    }

    DBVersion ||--o{ DatasetVersion : "releases"
    Dataset ||--o{ DatasetVersion : "has versions"
    Analysis }o--o{ DatasetVersion : "computed from"
    DBVersion ||--o{ Analysis : "records"
    Tool ||--o{ Analysis : "used by"
```

### Versioning example

A release can therefore contain datasets processed using different
pipeline versions and reference resources:

| **Dataset**              | **Dataset version** | **Release stage** | **Database version** |
| ------------------------ | ------------------- | ----------------- | -------------------- |
| _Nematostella vectensis_ | 2.0                 | Public            | v26.11.23            |
| _Hydra vulgaris_         | 1.3                 | Deprecated        | v26.11.23            |
| _Mnemiopsis leidyi_      | 0.1                 | Beta              | v26.11.23            |

This avoids reprocessing all datasets whenever a new pipeline version
becomes available.

Each analysis run is one entry, associated with the exact dataset
versions it was computed from:

| **Analysis (run)**             | **Date**   | **Dataset version(s)**                                   | **Database version** |
| ------------------------------ | ---------- | -------------------------------------------------------- | -------------------- |
| cross-species analysis (SAMAP) | 2026-10-06 | _N. vectensis_ 2.0 + _H. vulgaris_ 1.3 + _M. leidyi_ 0.1 | v26.10.06            |
| metacell                       | 2026-12-15 | _N. vectensis_ 2.1                                       | v26.12.15            |
| gene modules                   | 2026-12-15 | _N. vectensis_ 2.1                                       | v26.12.15            |
| cell type hierarchy            | 2026-12-15 | _N. vectensis_ 2.1                                       | v26.12.15            |
| gene modules                   | 2027-03-10 | _N. vectensis_ 2.2                                       | v27.03.10            |
| cross-species analysis (SAMAP) | 2027-05-10 | _N. vectensis_ 2.2 + _M. leidyi_ 0.1                     | v27.05.10            |

In this example, gene modules have been recalculated, adding new entries
associated with the new dataset version 2.2. The cross-species analysis was
later run on this new version.

```mermaid
gantt
    title Versioning example
    dateFormat YYYY-MM-DD
    axisFormat %Y-%m
    todayMarker off

    section Database
    v26.10.06 - SAMAP with 3 species  :crit, milestone, v1, 2026-10-06, 0d
    v26.11.23 - deprecate H. vulgaris :crit, milestone, v2, 2026-11-23, 0d
    v26.12.15 - N. vectensis 2.1      :crit, milestone, v3, 2026-12-15, 0d
    v27.03.10 - N. vectensis 2.2      :crit, milestone, v4, 2027-03-10, 0d
    v27.05.10 - SAMAP with 2 species  :crit, milestone, v5, 2027-05-10, 0d

    section Datasets
    N. vectensis 2.0             :done, d20, 2026-10-06, 2026-12-15

    N. vectensis 2.1             :done, d21, 2026-12-15, 2027-03-10
    metacell                     :milestone, m2, 2026-12-15, 0d
    gene modules                 :milestone, m3, 2026-12-15, 0d
    cell type hierarchy          :milestone, m4, 2026-12-15, 0d

    N. vectensis 2.2             :active, d22, 2027-03-10, 2027-05-10
    gene modules                 :milestone, m5, 2027-03-10, 0d

    M. leidyi 0.1                :active, ml, 2026-10-06, 2027-05-10
    SAMAP Cross-species analysis :milestone, m6, 2027-05-10, 0d

    H. vulgaris 1.3              :done, hv, 2026-10-06, 2026-11-23
    SAMAP Cross-species analysis :milestone, m1, 2026-10-06, 0d
```

### Workflow

A proposed maintenance workflow is:

1. **Data acquisition:** Identify new datasets or updates to existing
   datasets.
2. **Metadata registration:** Register dataset identifiers, source
   information, sample metadata, and accessions.
3. **Processing:** Process or reprocess data using the selected workflow.
4. **Quality control:** Evaluate processing results and consistency with
   atlas standards.
5. **Provenance registration:** Record pipeline, software, reference, and
   parameters.
6. **Ingestion:** Add validated dataset versions to the database.
7. **Release:** Publish a new database release in a public repository and
   update the public website.

## Long-term vision

New datasets can be integrated, existing datasets can be reprocessed, and
analytical methods can evolve without compromising the traceability,
reproducibility, or stability of previously published releases.

We also aim to:

- Automate release creation for more consistent and reliable versioning.
- All previous changes shall be archived and accessible in public
  repositories (such as Zenodo).

If you have any questions about our approach or would like to give your
feedback, contact us by email at
[bca@biodiversitycellatlas.org](mailto:bca@biodiversitycellatlas.org).
