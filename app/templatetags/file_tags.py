"""Custom Django template filters and tags for manipulating files."""

import os
from datetime import datetime

from django import template

register = template.Library()


@register.filter
def get_file_type(queryset, key):
    """Returns the first file in a queryset with a given file type."""
    return queryset.filter(type=key).first()


DATASET_REFERENCE_FILE_TYPES = "gene-annotation,gene-annotation-geneext,functional-annotation,preprocessing-report"


def reference_rows(files, file_types):
    """Build one {'label', 'file'} row per comma-separated file type."""
    types = files.model.file_types
    return [
        {"label": types.get(key, key), "file": files.filter(type=key).first()}
        for key in file_types.split(",")
    ]


@register.inclusion_tag("app/components/files/file_list.html")
def dataset_file_list(dataset, file_types=DATASET_REFERENCE_FILE_TYPES):
    """Render a dataset's reference files as a nested list."""
    rows = [row for row in reference_rows(dataset.files.all(), file_types) if row["file"]]
    return {"rows": rows}


@register.inclusion_tag("app/components/files/file_cell.html")
def dataset_file_cell(dataset, file_type):
    """Render a single dataset file cell: download link or dash."""
    return {"file": dataset.files.all().filter(type=file_type).first()}


@register.simple_tag(takes_context=True)
def file_last_modified(context, filename=None, date_format="%d %B %Y"):
    """
    Returns the last modified date of a given file or the current template.

    Args:
        context (dict): Template context.
        filename (str, optional): Path of file to check (default: current template).
        date_format (str): Date format (default: "%d %B %Y").

    Returns:
        str: Last modified date of the file (or "Unknown" if file is not found).
    """
    if filename is None:
        # Get current file
        template_name = context.template_name
        filename = template.loader.get_template(template_name).origin.name

    try:
        timestamp = os.path.getmtime(filename)
        return datetime.fromtimestamp(timestamp).strftime(date_format)
    except FileNotFoundError:
        return "Unknown"
