"""Update cell type colors from colored TSV files."""

from pathlib import Path

import pandas as pd

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from app.models import CellType, Dataset, MetacellType

COLOR_MODELS = (CellType, MetacellType)


class Command(BaseCommand):
    """Update cell type colors from colored TSV files without reloading metacells."""

    DEFAULT_COLOR = "#AAAAAA"

    help = "Update CellType and MetacellType colors from *_cell_to_celltype_broad_colored.tsv files."

    FILE_SUFFIX = "_cell_to_celltype_broad_colored.tsv"

    def add_arguments(self, parser):
        """Add command-line arguments."""
        parser.add_argument(
            "directory",
            type=Path,
            help="Directory containing cell type color TSV files.",
        )
        parser.add_argument(
            "--dataset",
            default=None,
            help="Only process this dataset internal_id. Example: --dataset acrmil01",
        )
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Overwrite colors that are already set (non-default).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse and report changes without modifying the database.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        """Update colors for all matching files."""
        directory = options["directory"]
        dry_run = options["dry_run"]

        if not directory.is_dir():
            raise CommandError(f"Directory does not exist: {directory}")

        files = sorted(directory.glob(f"*{self.FILE_SUFFIX}"))

        dataset_id = options.get("dataset")
        if dataset_id:
            files = [path for path in files if path.name == f"{dataset_id}{self.FILE_SUFFIX}"]

        if not files:
            ref = dataset_id or directory.name
            message = f"WARNING [{ref}]: no *{self.FILE_SUFFIX} files found in {directory}"

            if dataset_id:
                raise CommandError(message)

            self.stdout.write(self.style.WARNING(f"  {message}; skipping."))
            return

        total_updated = 0

        replace = options.get("replace")

        for filepath in files:
            updated = self.update_colors(filepath, dry_run=dry_run, replace=replace)
            total_updated += updated

        if dry_run:
            transaction.set_rollback(True)

        self.stdout.write(
            self.style.SUCCESS(f"Done. Updated {total_updated} colors in total.")
        )

    def update_colors(self, filepath, dry_run=False, replace=False):
        """Update colors for one dataset from its colored TSV file."""
        internal_id = filepath.name.removesuffix(self.FILE_SUFFIX)

        self.stdout.write(f"\n{filepath.name}")

        try:
            dataset = Dataset.objects.get(internal_id=internal_id)
        except Dataset.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f"  No dataset with internal_id={internal_id!r}")
            )
            return 0

        try:
            color_df = pd.read_csv(filepath, sep="\t")
        except Exception as exc:
            raise CommandError(f"Could not read {filepath}: {exc}") from exc

        if not {"cell_type_broad", "color"}.issubset(color_df.columns):
            raise CommandError(
                f"{filepath.name}: expected columns 'cell_type_broad' and 'color'"
            )

        colors = dict(
            zip(color_df["cell_type_broad"].str.strip(), color_df["color"].str.strip())
        )

        updated = 0

        for model in COLOR_MODELS:
            rows = list(model.objects.filter(dataset=dataset))

            if not rows:
                self.stdout.write(
                    self.style.WARNING(f"  No {model.__name__} rows for this dataset.")
                )
                continue

            changed = 0

            for row in rows:
                color = colors.get(row.name)

                if color is None or color == row.color:
                    continue

                # Keep colors that were already customized unless replacing.
                if not replace and row.color != self.DEFAULT_COLOR:
                    continue

                if dry_run:
                    self.stdout.write(
                        f"  {model.__name__} {row.name}: {row.color} -> {color}"
                    )
                else:
                    row.color = color
                    row.save(update_fields=["color"])

                changed += 1

            self.stdout.write(
                f"  {model.__name__}: updated {changed} of {len(rows)}."
            )
            updated += changed

        return updated
