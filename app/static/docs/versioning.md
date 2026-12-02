---
title: Database Versioning & Provenance
description: Policy for database versioning and tool provenance.
---

# Database Versioning & Provenance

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

- **All data changes are recorded and versioned.**
- Version records capture *how* a result was produced: inputs, tools,
  parameters, and database snapshot. Only the most recent output artefact
  persists in the database.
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

## Processing provenance

Each processed dataset records:

- The original raw data identifiers and source.
- The processing pipeline and its version.
- Software and relevant dependency versions.
- Reference genome and annotation versions.
- Processing parameters and configuration.
- Processing date.
- Quality-control metrics.
- The output dataset version.

Where possible, processing environments should be containerised and
workflows kept in version-controlled repositories for reproducibility.

## Versioning

A release is a snapshot of the database at a point in time. The BCA
database is maintained as a continuously evolving resource, and its
architecture allows individual datasets and analyses to evolve
independently. Each release carries a manifest listing the exact dataset
versions it contains. Releases are currently created manually: after a set
of changes lands in the database, a maintainer adds the matching
`DBVersion` entry with its version label, description, and the git commit
at which the database was in a working state.

### Data models

| Model | Role | Description |
| ----- | ---- | ----------- |
| `DBVersion` | Release (e.g. `v26.11.25`) | Global change snapshot that contains a `description` of changes and an associated git commit where the database version was in a working state. |
| `DatasetVersion` | Per-ingestion snapshot (e.g. `2.2`) | Linked to a `DBVersion`. A new version per dataset ingestion. |
| `Analysis` | One run of a command, script or pipeline | Records the `category` (e.g. orthology, phylogeny, metacell similarity), pins snapshot, dataset versions, tools, and parameters at run time. New analysis should be new entries. |
| `Tool` | Versioned tool, script or pipeline | Referenced by analyses by name and version (a new version is a new entry); a workflow's tools can group under a single tool (pipeline). |

```mermaid
erDiagram
    DBVersion {
        version string "e.g. v26.11.25"
        description text
        commit string "git commit"
        created datetime
    }
    Dataset {
        species Species
        name string
        description text
        release string "private | beta | public | deprecated"
    }
    DatasetVersion {
        version string "e.g. 2.2"
        description text
        metadata json
        db_version DBVersion
    }
    Analysis {
        category string
        description text
        metadata json "parameters"
        dataset_versions DatasetVersion "many-to-many"
        db_version DBVersion
    }
    Tool {
        tool string "name"
        version string
        url url
        pipeline Tool "optional parent tool"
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

| **Dataset** | **Dataset version** | **Release stage** | **Database version** |
| ----------- | ------------------- | ----------------- | -------------------- |
| *Nematostella vectensis* | 2.0 | Public | v26.10.6 |
| *Hydra vulgaris* | 1.3 | Deprecated | v26.10.6 |
| *Mnemiopsis leidyi* | 0.1 | Beta | v26.11.23 |

This avoids reprocessing all datasets whenever a new pipeline version
becomes available.

Each analysis run is one entry, associated with the exact dataset
versions it was computed from:

| **Analysis (run)** | **Date** | **Dataset version(s)** | **Database version** |
| ------------------ | -------- | ---------------------- | -------------------- |
| cross-species analysis (SAMAP) | 2026-10-06 | *N. vectensis* 2.0 · *H. vulgaris* 1.0 · *M. leidyi* 1.0 | v26.10.06 |
| metacell | 2026-12-15 | *N. vectensis* 2.1 | v26.12.15 |
| gene modules | 2026-12-15 | *N. vectensis* 2.1 | v26.12.15 |
| cell type hierarchy | 2026-12-15 | *N. vectensis* 2.1 | v26.12.15 |
| gene modules | 2027-03-10 | *N. vectensis* 2.2 | v27.03.10 |
| cross-species analysis (SAMAP) | 2027-03-10 | *N. vectensis* 2.2 · *H. vulgaris* 1.0 · *M. leidyi* 1.0 | v27.03.10 |

In this example, gene modules have been recalculated, adding new entries
associated with the new dataset version 2.2. The cross-species analysis was
then run on this new version.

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
   parameter versions.
6. **Integration:** Add validated dataset versions to the database.
7. **Release:** Publish a new release with an updated dataset manifest and
   release documentation.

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
