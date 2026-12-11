"""App models."""

import hashlib
import re
from pathlib import Path

from colorfield.fields import ColorField
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.text import slugify


class AutoSlugMixin(models.Model):
    """Abstract mixin to add an automatic slug to the model."""

    slug = models.SlugField(unique=True, null=True, max_length=255)

    class Meta:
        """Meta options."""

        abstract = True

    def save(self, *args, **kwargs):
        """Format the model representation for safe use in URLs."""

        if not self.slug:
            self.slug = slugify(str(self))
        super().save(*args, **kwargs)


class DynamicSlugMixin(models.Model):
    """Abstract mixin to create slug dynamically."""

    class Meta:
        """Meta options."""

        abstract = True

    @property
    def slug(self):
        """
        Format the model representation for safe use in URLs.

        Example:
            For 'Trichoplax adhaerens', returns 'trichoplax-adhaerens'.
        """
        return slugify(str(self))


class ImageSourceMixin(models.Model):
    """Abstract model mixin for models that have an image source field."""

    class Meta:
        """Meta options."""

        abstract = True

    @property
    def image_source(self):
        """
        Extract the image source domain based on the image URL.

        Example:
            For https://test.wikimedia.org/path/img.jpg, returns Wikimedia.
        """
        if not self.image_url:
            return None

        regex = r"https?://(?:[a-zA-Z0-9-]+\.)?([a-zA-Z0-9-]+)\."
        match = re.match(regex, self.image_url)
        if match:
            return match.group(1).capitalize()
        return None


class ExternalQueryMixin:
    """Mixin to provide query link to external website."""

    source_name = "DOI"
    query_term_field = "doi"

    @property
    def source(self):
        """Return Source instance."""
        return Source.objects.get(name=self.source_name)

    @property
    def query_term(self):
        """Return query term."""
        return getattr(self, self.query_term_field, None)

    @property
    def query_url(self):
        """Return external URL to query term."""
        url = self.source.query_url
        term = self.query_term
        if url and term:
            return url.replace("{{id}}", term)
        return None

    def get_source_html_link(self, label=None):
        """Get HTML link to external source querying for this term."""
        url = self.query_url
        label = label or self.query_term
        html = f"""
            <a href="{url}" target="_blank">
                {label}
            </a>
        """
        return mark_safe(html)  # nosec B703, B308


class HtmlLinkMixin:
    """Mixin to get HTML links for Species and Dataset objects."""

    def get_image_html(self):
        """Return HTML image for this species or dataset."""
        image_url = self.get_image_url()
        label = self.get_label()
        html = f"<img class='rounded' alt='Image of {label}' width='25px' src='{image_url}'>"
        return mark_safe(html)  # nosec B703, B308

    def get_html_label_with_image(self, show_common_name=False):
        """Return HTML of image and label."""
        html = self.get_html()
        name = self.common_name

        # Add species common name
        if show_common_name and name:
            html += f" <span class='text-secondary small'>{name}</span>"

        html = f"{self.get_image_html()} <span>{html}</span>"
        return mark_safe(html)  # nosec B703, B308

    def get_html_link(self, url=None, show_common_name=False, inline=False):
        """Return HTML representation linking to species or dataset."""
        url = self.get_absolute_url() if url is None else url

        # Inline other HTML elements or not
        link_class = "d-flex align-items-center gap-1" if not inline else ""

        html = f"""
            <a class="{link_class}" href="{url}">
                {self.get_html_label_with_image(show_common_name)}
            </a>
        """
        return mark_safe(html)  # nosec B703, B308

    def get_named_html_link(self, url=None):
        """Return HTML representation with common name."""
        return self.get_html_link(url=url, show_common_name=True)

    def get_inline_html_link(self, url=None):
        """Return inline HTML representation."""
        return self.get_html_link(url=url, inline=True)


class Species(AutoSlugMixin, ImageSourceMixin, HtmlLinkMixin):
    """Species model."""

    common_name = models.CharField(max_length=100, null=True, help_text="Common name of the species.")
    scientific_name = models.CharField(max_length=100, unique=True, help_text="Scientific name of the species.")
    description = models.TextField(blank=True, null=True, help_text="Species description.")
    image_url = models.URLField(blank=True, null=True, help_text="URL for species image.")

    @property
    def division(self):
        """Return species division."""
        return self.meta_set.get(key="division").value

    @property
    def kingdom(self):
        """Return species kingdom."""
        return self.meta_set.get(key="kingdom").value

    @property
    def phylum(self):
        """Return species phylum."""
        return self.meta_set.get(key="phylum").value

    @property
    def proteome(self):
        """Return proteome file."""
        return self.files.get(type="Proteome")

    def get_label(self):
        """Return species label."""
        return self.scientific_name

    def get_image_url(self):
        """Return image URL from species."""
        return self.image_url

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return reverse("species_entry", args=[self.scientific_name])

    def get_gene_list_url(self):
        """Return URL for list of genes for this species."""
        return reverse("gene_entry", args=[self.slug])

    def get_genemodule_list_url(self):
        """Return URL for list of gene modules for this species."""
        return reverse("gene_module_entry", args=[self.slug])

    def get_genelist_list_url(self, genelist):
        """Return URL for list of gene lists for this species."""
        return reverse("gene_list_entry", args=[genelist, self.slug])

    def get_domain_list_url(self, domain):
        """Return URL for list of domains for this species."""
        return reverse("domain_entry", args=[domain, self.slug])

    def get_html(self):
        """Return HTML representation of the species name."""
        unspecified = " sp."
        species = self.scientific_name

        if species.lower().endswith(unspecified):
            genus = species.replace(unspecified, "")
            html = f"<i>{genus}</i>{unspecified}"
        else:
            html = f"<i>{species}</i>"
        return mark_safe(html)  # nosec B703, B308

    def get_genes_html_link(self):
        """Return HTML representation linking to list of genes."""
        url = self.get_gene_list_url()
        return self.get_html_link(url, show_common_name=True)

    class Meta:
        """Meta options."""

        verbose_name = "species"
        verbose_name_plural = verbose_name
        ordering = ["scientific_name"]

    def __str__(self):
        """String representation."""
        return self.get_label()


class Source(models.Model):
    """Data source."""

    name = models.CharField(max_length=255, unique=True, help_text="Source name.")
    description = models.TextField(blank=True, null=True, help_text="Source description.")
    url = models.URLField(blank=True, null=True, help_text="Source URL.")
    query_url = models.URLField(blank=True, null=True, help_text="Source query URL.")
    version = models.CharField(max_length=50, blank=True, null=True, help_text="Source version.")

    def get_html_link(self):
        """Return HTML representation linking to the Source URL."""

        html = f"""
            <a href="{self.url}" target="_blank">
                <span>{self.name}</span>
            </a>
        """
        return mark_safe(html)  # nosec B703, B308

    def __str__(self):
        """String representation."""
        return self.name


class Publication(ExternalQueryMixin, models.Model):
    """Scientific article."""

    title = models.CharField(max_length=500, help_text="Publication title.")
    authors = models.TextField(help_text="Comma-separated list of authors.")
    year = models.PositiveIntegerField(help_text="Year of publication.")
    journal = models.CharField(max_length=255, help_text="Journal.")

    # Identifiers
    doi = models.CharField(max_length=255, unique=True, help_text="DOI (Digital Object Identifier).")
    pmid = models.CharField(max_length=20, unique=True, help_text="PubMed identifier.")

    def format_author_name(self, author):
        """Return full name for groups, last name for people."""
        name = author.strip()

        # Check if author is a collective
        group_keywords = {"consortium", "committee", "group", "team", "collaboration", "project"}
        if not set(name.lower().split()) & group_keywords:
            name = name.split()[-1]
        return name

    def create_short_citation(self):
        """Return a condensed in-line citation like 'Darwin et al., 2017'."""
        if self.authors == "":
            return f"Unknown, {self.year}"

        # Format name of first author
        authors = self.authors.split(",")
        first = self.format_author_name(authors[0])
        if len(authors) == 1:
            citation = f"{first}, {self.year}"
        elif len(authors) == 2:
            # Format name of second author
            second = self.format_author_name(authors[1])
            citation = f"{first} & {second}, {self.year}"
        else:
            citation = f"{first} et al., {self.year}"
        return citation

    def get_source_html_link(self):
        """Override label to display for the source HTML link."""
        citation = self.create_short_citation()
        citation = citation.replace("et al.", "<i>et al.</i>")

        # Return only citation if there is no DOI to link to
        if not self.doi:
            return citation
        return super().get_source_html_link(citation)

    def __str__(self):
        """String representation."""
        return self.create_short_citation()


class Dataset(AutoSlugMixin, ImageSourceMixin, HtmlLinkMixin):
    """Dataset model."""

    internal_id = models.CharField(max_length=255, blank=True, null=True, help_text="Internal identifier.")
    species = models.ForeignKey(Species, on_delete=models.CASCADE, related_name="datasets")
    name = models.CharField(max_length=255, default=None, null=True, help_text="Name of the dataset.")
    description = models.TextField(blank=True, null=True, help_text="Description of the dataset.")
    image_url = models.URLField(blank=True, null=True, help_text="URL for dataset image.")
    date_created = models.DateTimeField(auto_now_add=True, help_text="Timestamp when the dataset was created.")
    date_updated = models.DateTimeField(auto_now=True, help_text="Timestamp when the dataset was last updated.")

    platform = models.CharField(max_length=255, blank=True, null=True, help_text="Sequencing platform.")
    publication = models.ForeignKey(Publication, on_delete=models.SET_NULL, null=True, help_text="Dataset publication.")

    release_stages = {
        "private": "Private (access-restricted)",
        "beta": "Public beta",
        "public": "Public",
        "deprecated": "Deprecated",
    }
    release = models.CharField(max_length=20, default="public", choices=release_stages, help_text="Release stage.")

    # Dataset order: only required if relevant, such as in the case of
    # developmental stages
    order = models.PositiveIntegerField(
        default=0,
        help_text="Order of the dataset (for ordinal sets like developmental stages).",
    )

    @property
    def common_name(self):
        """Return species common name."""
        return self.species.common_name

    @property
    def is_private(self):
        """Return whether the dataset is access-restricted."""
        return self.release == "private"

    @property
    def is_beta(self):
        """Return whether the dataset is in beta."""
        return self.release in ("private", "beta")

    @property
    def current_version(self):
        """Return the most recent dataset version."""
        return self.versions.first()

    def get_label(self, html=False):
        """Return dataset label."""
        species = self.species.get_html() if html else self.species
        label = f"{species} ({self.name})" if self.name else f"{species}"

        # Append non-public release stage to label
        if self.release != "public":
            if html:
                label += f" {self.get_release_badge_html()}"
            else:
                label += f" [{self.release}]"
        return label

    def get_release_badge_html(self):
        """Return HTML badge for the dataset release stage."""
        badges = {"beta": "warning", "private": "danger", "deprecated": "secondary"}
        color = badges.get(self.release)
        if color is None:
            return ""
        return mark_safe(f"<span class='badge p-1 fw-normal text-bg-{color}'>{self.release}</span>")  # nosec B703, B308

    def get_image_url(self):
        """Return image URL from dataset or species."""
        return self.image_url or self.species.image_url

    def get_html(self):
        """Return HTML representation of the dataset."""
        return mark_safe(self.get_label(html=True))  # nosec B703, B308

    def get_gene_modules_html_link(self):
        """Return HTML representation linking to list of gene modules."""
        url = self.get_gene_module_list_url()
        return self.get_html_link(url, show_common_name=True)

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return reverse("atlas_info", args=[str(self.slug)])

    def get_gene_url(self, gene):
        """Return URL for this entry and given gene."""
        return reverse("atlas_gene", args=[str(self.slug), str(gene)])

    def get_gene_module_list_url(self):
        """Return URL for this entry and given gene module."""
        return reverse("gene_module_entry", args=[self.slug])

    class Meta:
        """Meta options."""

        unique_together = ("species", "name")
        ordering = ["species__scientific_name", "order"]

    def __str__(self):
        """String representation."""
        return self.get_label()


class DatasetVersion(models.Model):
    """Dataset version history."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="versions")
    version = models.CharField(
        max_length=50, blank=True, null=True, default=None, help_text="Dataset version, e.g. 2.2."
    )
    db_version = models.ForeignKey(
        "DBVersion", on_delete=models.SET_NULL, null=True, help_text="Associated version of the database."
    )
    description = models.TextField(blank=True, help_text="Description of the changes in this version.")
    metadata = models.JSONField(default=dict, blank=True, help_text="Free-form per-version metadata.")
    created = models.DateTimeField(auto_now_add=True, help_text="Timestamp when the version was created.")

    class Meta:
        """Meta options."""

        ordering = ["-created"]
        indexes = [models.Index(fields=["dataset", "-created"])]

    def __str__(self):
        """String representation."""
        return f"{self.dataset.slug} - version {self.created:%Y-%m-%d}"


class Tool(models.Model):
    """Tool catalog entry, including pipelines."""

    tool = models.CharField(max_length=255, help_text="Tool name.")
    version = models.CharField(max_length=50, blank=True, help_text="Tool version.")
    url = models.URLField(blank=True, help_text="URL of the tool.")
    publications = models.ManyToManyField(
        Publication, blank=True, related_name="tools", help_text="Publications associated with the tool."
    )
    description = models.TextField(blank=True, help_text="Tool description.")
    notes = models.TextField(blank=True, help_text="Notes.")
    pipeline = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tools",
        help_text="Associated pipeline.",
    )

    class Meta:
        """Meta options."""

        constraints = [models.UniqueConstraint(fields=["tool", "version"], name="unique_tool_name_version")]
        ordering = ["tool"]

    def __str__(self):
        """String representation."""
        return f"{self.tool} {self.version}".strip()


class Analysis(models.Model):
    """Analysis run."""

    categories = {
        "orthology": "Orthology",
        "phylogeny": "Phylogeny",
        "cross_species": "Cross-species",
        "gene_modules": "Gene modules",
        "expression_conservation": "Expression conservation",
        "metacell_similarity": "Metacell type similarity",
        "other": "Other",
    }
    category = models.CharField(max_length=50, choices=categories, help_text="Analysis category.")
    description = models.TextField(blank=True, help_text="Analysis description.")
    notes = models.TextField(blank=True, help_text="Notes.")
    metadata = models.JSONField(default=dict, blank=True, help_text="Analysis metadata (such as parameters).")
    dataset_versions = models.ManyToManyField(
        DatasetVersion, blank=True, related_name="analyses", help_text="Associated dataset versions."
    )
    db_version = models.ForeignKey(
        "DBVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Database snapshot the analysis ran against.",
    )
    tools = models.ManyToManyField(Tool, blank=True, related_name="analyses")
    created = models.DateTimeField(auto_now_add=True, help_text="Timestamp when the analysis was created.")

    class Meta:
        """Meta options."""

        ordering = ["-created"]

    def get_label(self):
        """Return analysis label."""
        if not self.pk:
            return self.get_category_display()
        versions = ", ".join(str(dv) for dv in self.dataset_versions.all())
        return f"{self.get_category_display()}: {versions}" if versions else self.get_category_display()

    def __str__(self):
        """String representation."""
        return self.get_label()


class QualityControl(models.Model):
    """Quality control metrics."""

    type = models.CharField(max_length=100, help_text="Type of quality control.")
    name = models.CharField(max_length=100, help_text="Name of quality control metric.", unique=True)
    description = models.CharField(max_length=255, help_text="Description.", null=True)
    datasets = models.ManyToManyField(Dataset, through="DatasetQualityControl", related_name="qc_terms")

    def __str__(self):
        """String representation."""
        return self.name


class DatasetQualityControl(models.Model):
    """Quality control values for a dataset."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="qc")
    metric = models.ForeignKey(QualityControl, on_delete=models.CASCADE)
    value = models.CharField(max_length=100, null=True, help_text="Quality control value.")

    class Meta:
        """Meta options."""

        unique_together = ("dataset", "metric")

    def __str__(self):
        """String representation."""
        return f"{self.dataset}, {self.metric}: {self.value or 'NA'}"


class FileMixin(models.Model):
    slug = models.SlugField(unique=True, blank=True, max_length=255)
    checksum = models.CharField(max_length=64, editable=False, help_text="SHA256 digest.")
    file = models.FileField(help_text="File.")
    type = models.CharField(max_length=255, help_text="File type.")

    compression_suffixes = (".gz", ".gzip", ".bz2", ".zst", ".xz")

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        """Compute file checksum and generate slug before saving."""
        if self.file:
            hasher = hashlib.sha256()
            for chunk in self.file.chunks():
                hasher.update(chunk)
            self.checksum = hasher.hexdigest()

            if not self.slug:
                self.slug = slugify(self.label)
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def label(self):
        """Return formatted label."""
        return self.type

    @property
    def compression(self):
        """Return the trailing compression suffix, e.g. '.gz', or '' if none."""
        name = Path(self.file.name).name.lower()
        return next((suffix for suffix in self.compression_suffixes if name.endswith(suffix)), "")

    @property
    def ext(self):
        """Return filename extension, without the compression suffix."""
        name = Path(self.file.name).name
        if self.compression:
            name = name[: -len(self.compression)]
        return Path(name).suffix.lstrip(".")

    @property
    def filename(self):
        """Return suggested download filename, including the compression suffix."""
        return f"{self}.{self.ext}{self.compression}"

    def __str__(self):
        """String representation."""
        return self.label


class GlobalFile(FileMixin):
    """File model for global files."""

    file_types = {
        "go-basic-obo": "Gene Ontology OBO file (basic version)",
        "tree-of-life": "Tree of Life Newick file",
        "orthology": "Orthology assignments",
    }
    type = models.CharField(max_length=255, choices=file_types, help_text="File type.")


class SpeciesFile(FileMixin):
    """File model for a species."""

    species = models.ForeignKey(Species, on_delete=models.CASCADE, related_name="files")
    file_types = {
        "Genome": "Genome",
        "Proteome": "Proteome",
        "DIAMOND": "DIAMOND database",
    }
    type = models.CharField(max_length=255, choices=file_types, help_text="File type.")

    @property
    def label(self):
        """Return formatted label."""
        return f"{self.species.scientific_name} - {self.type}"

    class Meta:
        """Meta options."""

        unique_together = ["species", "type"]


class DatasetFile(FileMixin):
    """File model for a Dataset."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="files")
    file_types = {
        "singlecell_umifrac": "UMI fractions (single-cell)",
        "functional-annotation": "Functional annotation",
        "gene-annotation": "Gene annotation",
        "gene-annotation-geneext": "Gene annotation (GeneExt)",
        "preprocessing-report": "Preprocessing report",
    }
    type = models.CharField(max_length=255, choices=file_types, help_text="File type.")

    @property
    def label(self):
        """Return formatted label."""
        return f"{self.dataset.get_label()} - {self.type}"

    class Meta:
        """Meta options."""

        unique_together = ["dataset", "type"]

    def __str__(self):
        """String representation."""
        return f"{self.dataset.slug} - {self.type}"


class Meta(models.Model):
    """Metadata model for a species."""

    species = models.ForeignKey(Species, on_delete=models.CASCADE)
    key = models.CharField(max_length=100, help_text="Metadata key.")
    value = models.CharField(max_length=100, help_text="Metadata value.")
    query_term = models.CharField(max_length=100, null=True, help_text="Term to use in query URL.")
    source = models.ForeignKey(Source, on_delete=models.SET_NULL, null=True)

    @property
    def query_url(self) -> str | None:
        """Build query URL."""
        url = getattr(self.source, "query_url", None)
        term = self.query_term
        if url and term:
            url = url.replace("{{id}}", term)
        else:
            url = None
        return url

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return self.query_url

    @property
    def label(self):
        """Return formatted label."""
        label = self.key
        if label == "taxon_id":
            label = "Taxon ID"
        else:
            label = label.capitalize()
        return label

    class Meta:
        """Meta options."""

        unique_together = ["species", "key", "value"]
        verbose_name = "meta"
        verbose_name_plural = verbose_name

    def __str__(self):
        """String representation."""
        return f"{self.key.capitalize()}: {self.value}"


class MetacellType(DynamicSlugMixin):
    """Metacell type model."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="metacell_types")
    name = models.CharField()
    color = ColorField(default="#AAAAAA")

    class Meta:
        """Meta options."""

        unique_together = ["dataset", "name"]
        indexes = [models.Index(fields=["dataset", "name"])]

    def __str__(self):
        """String representation."""
        return self.name

    def __lt__(self, other):
        """Compare object with another by name."""
        if isinstance(other, MetacellType):
            return self.name < other.name
        return NotImplemented


class CellTypeTree(models.Model):
    """Cell type trees per dataset."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="cell_type_trees")
    newick = models.TextField(help_text="Cell type tree in Newick format.")

    def __str__(self):
        """String representation."""
        return f"{self.dataset} cell type tree"


class CellTypeTreeNode(models.Model):
    """Metadata for a node in a cell type tree."""

    tree = models.ForeignKey(CellTypeTree, on_delete=models.CASCADE, related_name="nodes")
    node = models.CharField(max_length=255)
    color = ColorField(default="#AAAAAA")
    significant = models.BooleanField(null=True, blank=True)

    class Meta:
        """Meta options."""

        unique_together = ["tree", "node"]

    def __str__(self):
        """String representation."""
        return f"{self.tree} - {self.node}"


class CellTypeTreeNodeMarker(models.Model):
    """Precomputed marker gene statistics for a cell type tree node."""

    node = models.ForeignKey(CellTypeTreeNode, on_delete=models.CASCADE, related_name="markers")
    gene = models.ForeignKey("Gene", on_delete=models.CASCADE, related_name="node_markers")
    p_value = models.FloatField()
    q_value = models.FloatField()
    avg_log2fc = models.FloatField()
    pct_1 = models.FloatField(help_text="Fraction of group 1 (focus node) expressing the gene.")
    pct_2 = models.FloatField(help_text="Fraction of group 2 (comparison) expressing the gene.")

    class Meta:
        """Meta options."""

        unique_together = ["node", "gene"]
        indexes = [models.Index(fields=["gene"], name="app_cttnode_marker_gene_idx")]

    def __str__(self):
        """String representation."""
        return f"{self.node} - {self.gene}"


class CellType(DynamicSlugMixin):
    """Cell type model."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="cell_types")
    name = models.CharField()
    color = ColorField(default="#AAAAAA")

    class Meta:
        """Meta options."""

        unique_together = ["dataset", "name"]
        indexes = [models.Index(fields=["dataset", "name"])]

    def __str__(self):
        """String representation."""
        return self.name

    def __lt__(self, other):
        """Compare object with another by name."""
        if isinstance(other, CellType):
            return self.name < other.name
        return NotImplemented


class MetacellEdge(models.Model):
    """Metacell edge model (used for scatter plots)."""

    metacell = models.ForeignKey("Metacell", related_name="from_edges", on_delete=models.CASCADE)
    metacell2 = models.ForeignKey("Metacell", related_name="to_edges", on_delete=models.CASCADE)
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="metacell_edges")
    weight = models.FloatField(null=True, blank=True)

    def __str__(self):
        """String representation."""
        return f"{self.metacell} - {self.metacell2}"


class Metacell(models.Model):
    """Metacell model."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="metacells")
    type = models.ForeignKey(MetacellType, on_delete=models.SET_NULL, blank=True, null=True)
    name = models.CharField(max_length=100)

    x = models.FloatField(null=True)
    y = models.FloatField(null=True)
    cytotrace = models.FloatField(null=True)
    median_umis = models.FloatField(null=True)
    order = models.PositiveIntegerField(null=True, blank=True)

    edges = models.ManyToManyField("self", through="MetacellEdge", symmetrical=True)

    class Meta:
        """Meta options."""

        unique_together = ["name", "dataset"]

    def __str__(self):
        """String representation."""
        return self.name


class MetacellCount(models.Model):
    """Metacell statistics per dataset."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="metacell_stats")
    metacell = models.ForeignKey(Metacell, on_delete=models.CASCADE, related_name="stats")
    cells = models.IntegerField()
    umis = models.IntegerField()


class SingleCell(models.Model):
    """Single cell model per dataset."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="sc")
    name = models.CharField(max_length=100)
    metacell = models.ForeignKey(Metacell, on_delete=models.SET_NULL, blank=True, null=True)
    type = models.ForeignKey(CellType, on_delete=models.SET_NULL, blank=True, null=True)

    x = models.FloatField(null=True)
    y = models.FloatField(null=True)
    cytotrace = models.FloatField(null=True)
    median_umis = models.FloatField(null=True)

    class Meta:
        """Meta options."""

        unique_together = ["name", "dataset"]

    def __str__(self):
        """String representation."""
        return self.name


class Domain(ExternalQueryMixin, models.Model):
    """Gene domain model."""

    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=400, blank=True, null=True)

    source_name = "Pfam"
    query_term_field = "name"

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return reverse("domain_entry", args=[self.name])

    def get_html_link(self, url=None):
        """Return link to this entry formatted in HTML."""
        url = self.get_absolute_url() if url is None else url
        label = self.name

        html = f'<a href="{url}">{label}</a>'
        return mark_safe(html)  # nosec B703, B308

    class Meta:
        """Meta options."""

        ordering = ["name"]
        indexes = [GinIndex(fields=["name"], name="domain_name_trgm_gin", opclasses=["gin_trgm_ops"])]

    def __str__(self):
        """String representation."""
        return str(self.name)


class GeneList(models.Model):
    """Gene list model."""

    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=400, blank=True, null=True)

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return reverse("gene_list_entry", args=[self.name])

    def get_html_link(self, url=None):
        """Return link to this entry formatted in HTML."""
        url = self.get_absolute_url() if url is None else url
        label = self.name

        html = f'<a href="{url}">{label}</a>'
        return mark_safe(html)  # nosec B703, B308

    class Meta:
        """Meta options."""

        ordering = ["name"]

    def __str__(self):
        """String representation."""
        return str(self.name)


class Gene(DynamicSlugMixin):
    """Gene model per species."""

    species = models.ForeignKey(Species, on_delete=models.CASCADE, related_name="genes")
    name = models.CharField(max_length=100)
    symbol = models.CharField(max_length=100, blank=True, null=True, help_text="Gene symbol.")
    description = models.CharField(max_length=400, blank=True, null=True)
    domains = models.ManyToManyField(Domain)
    genelists = models.ManyToManyField(GeneList, related_name="genes")
    correlations = models.ManyToManyField("self", through="GeneCorrelation", symmetrical=True)

    @property
    def slug(self):
        """Slugify gene based on species and gene name."""
        return slugify(f"{self.species.slug}_{self!s}")

    def genelist_names(self):
        """Return all gene list names associated with this gene."""
        return [genelist.name for genelist in self.genelists.all()]

    genelist_names.short_description = "Gene lists"

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return reverse("gene_entry", args=[self.species.slug, self.name])

    def get_html_link(self, url=None):
        """Return link to this entry formatted in HTML."""
        url = self.get_absolute_url() if url is None else url
        label = self.name

        html = f'<a class="text-break" href="{url}">{label}</a>'
        return mark_safe(html)  # nosec B703, B308

    def get_orthogroup_html_links(self):
        """Return link to orthogroups in HTML format."""
        orthogroups = self.orthogroups.all()
        html = ", ".join(o.get_html_link() for o in orthogroups)
        return mark_safe(html)  # nosec B703, B308

    def get_domain_html_links(self):
        """Return comma-separated domain links for a gene in HTML format."""
        domains = self.domains.all()
        html = ", ".join(d.get_html_link() for d in domains)
        return mark_safe(html)  # nosec B703, B308

    def get_genelist_html_links(self):
        """Return comma-separated gene list links for a gene in HTML format."""
        lists = self.genelists.all()
        html = ", ".join(e.get_html_link() for e in lists)
        return mark_safe(html)  # nosec B703, B308

    class Meta:
        """Meta options."""

        unique_together = ["name", "species"]
        ordering = ["species", "name"]
        indexes = [
            GinIndex(
                fields=["name", "description"],
                name="gene_name_desc_trgm_gin",
                opclasses=["gin_trgm_ops", "gin_trgm_ops"],
            ),
        ]

    def __str__(self):
        """String representation."""
        return str(self.name)


class GeneModule(models.Model):
    """Gene module model."""

    name = models.CharField(max_length=100)
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="gene_modules")
    genes = models.ManyToManyField("Gene", through="GeneModuleMembership")

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return reverse("gene_module_entry", args=[self.dataset.slug, self.name])

    def get_html_link(self):
        """Return link to this entry formatted in HTML."""
        url = self.get_absolute_url()
        label = self.name

        html = f'<a href="{url}">{label}</a>'
        return mark_safe(html)  # nosec B703, B308

    def get_gene_hubs(self, n=5):
        """Return top gene hubs."""
        return self.membership.order_by("-membership_score")[:n]

    def get_top_transcription_factors(self, n=5):
        """Return top transcription factors."""
        tf_genes = self.membership.filter(
            gene__species=self.dataset.species, gene__genelists__name="Transcription factors"
        )
        return tf_genes.order_by("-membership_score")[:n]

    class Meta:
        """Meta options."""

        ordering = ["dataset", "name"]
        indexes = [models.Index(fields=["name"], name="app_genemodule_name_idx")]

    def __str__(self):
        """String representation."""
        return str(self.name)


class GeneModuleMembership(models.Model):
    """Gene module membership for each gene."""

    module = models.ForeignKey("GeneModule", on_delete=models.CASCADE, related_name="membership")
    gene = models.ForeignKey("Gene", on_delete=models.CASCADE, related_name="modules")
    membership_score = models.DecimalField(max_digits=4, decimal_places=3, blank=True, null=True)

    class Meta:
        """Meta options."""

        unique_together = ("gene", "module")
        ordering = ["module__dataset__order", "module__name"]

    def __str__(self):
        """String representation."""
        return f"{self.module} - {self.gene} - {self.membership_score}"


class GeneModuleEigengene(models.Model):
    """Module eigengene values for each metacell."""

    module = models.ForeignKey("GeneModule", on_delete=models.CASCADE, related_name="eigengene_values")
    metacell = models.ForeignKey("Metacell", on_delete=models.CASCADE)
    eigengene_value = models.DecimalField(max_digits=4, decimal_places=3, blank=True, null=True)

    class Meta:
        """Meta options."""

        unique_together = ("module", "metacell")

    def __str__(self):
        """String representation."""
        return f"{self.module} - {self.metacell} - {self.eigengene_value}"


class GeneCorrelation(models.Model):
    """Gene correlation model per dataset."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="gene_corr")
    gene = models.ForeignKey(Gene, on_delete=models.CASCADE, related_name="gene")
    gene2 = models.ForeignKey(Gene, on_delete=models.CASCADE, related_name="gene2")

    spearman = models.DecimalField(max_digits=3, decimal_places=2, blank=True, null=True)
    pearson = models.DecimalField(max_digits=3, decimal_places=2, blank=True, null=True)

    class Meta:
        """Meta options."""

        unique_together = ("dataset", "gene", "gene2")

    def __str__(self):
        """String representation."""
        return f"{self.gene.name} - {self.gene2.name}"


class MetacellGeneExpression(models.Model):
    """Metacell gene expression model per dataset."""

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="mge")
    gene = models.ForeignKey(Gene, on_delete=models.CASCADE, related_name="mge")
    metacell = models.ForeignKey(Metacell, on_delete=models.CASCADE, related_name="mge")
    umi_raw = models.FloatField(blank=True, null=True)
    umifrac = models.FloatField(blank=True, null=True)
    fold_change = models.FloatField(blank=True, null=True)

    class Meta:
        """Meta options."""

        unique_together = ["gene", "metacell", "dataset"]
        verbose_name = "metacell gene expression"
        verbose_name_plural = verbose_name
        indexes = [
            # Covering index for the markers query (rest.views.MetacellMarkerViewSet):
            # an index-only scan of a dataset slice, pre-ordered by gene for a
            # streaming GroupAggregate. Created concurrently in migration 0014.
            models.Index(
                fields=["dataset", "gene"],
                include=["metacell", "umi_raw", "fold_change"],
                name="app_mge_dataset_gene_covering",
            ),
        ]

    def __str__(self):
        """String representation."""
        return f"{self.gene} {self.metacell}"


class SingleCellGeneExpression(models.Model):
    """Single cell gene expression model per dataset."""

    dataset = models.CharField(max_length=200)
    gene = models.CharField(max_length=200)
    single_cell = models.CharField(max_length=200)
    umifrac = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)

    class Meta:
        """Meta options."""

        managed = False
        verbose_name = "single-cell gene expression"
        verbose_name_plural = verbose_name

    def __str__(self):
        """String representation."""
        return f"{self.gene} {self.single_cell}"


class Orthogroup(models.Model):
    """Orthogroup model."""

    name = models.CharField(max_length=100, unique=True)
    genes = models.ManyToManyField(Gene, through="Ortholog", related_name="orthogroups")

    def get_absolute_url(self):
        """Return absolute URL for this entry."""
        return reverse("orthogroup_entry", args=[self.name])

    def get_html_link(self, label=None):
        """Return link to this entry formatted in HTML."""
        # Get a ortholog object based on orthogroup
        url = self.get_absolute_url()
        label = label or str(self)

        html = f'<a href="{url}">{label}</a>'
        return mark_safe(html)  # nosec B703, B308

    class Meta:
        """Meta options."""

        ordering = ["name"]

    def __str__(self):
        """String representation."""
        count = self.orthologs.count()
        label = "orthologs" if count != 1 else "ortholog"
        return f"{self.name} ({count} {label})"


class Ortholog(models.Model):
    """Ortholog model."""

    species = models.ForeignKey(Species, on_delete=models.CASCADE, related_name="orthologs")
    gene = models.ForeignKey(Gene, on_delete=models.CASCADE, related_name="orthologs")
    orthogroup = models.ForeignKey(Orthogroup, on_delete=models.CASCADE, related_name="orthologs")

    @property
    def expression(self):
        """Return all values of metacell gene expression."""
        return self.gene.mge.all()

    class Meta:
        """Meta options."""

        unique_together = ["gene", "orthogroup"]
        verbose_name = "ortholog"
        ordering = ["species", "gene"]

    def __str__(self):
        """String representation."""
        return f"{self.orthogroup.name}:{self.gene} ({self.species})"


class ExpressionConservation(models.Model):
    """Expression conservation between two orthologs across datasets."""

    orthogroup = models.ForeignKey(
        Orthogroup,
        on_delete=models.CASCADE,
        related_name="conservations",
        help_text="Orthogroup the conservation belongs to.",
    )
    gene = models.ForeignKey(
        Gene, on_delete=models.CASCADE, related_name="conservations_as", help_text="First gene in the ortholog pair."
    )
    gene2 = models.ForeignKey(
        Gene, on_delete=models.CASCADE, related_name="conservations2_as", help_text="Second gene in the ortholog pair."
    )
    dataset = models.ForeignKey(
        Dataset, on_delete=models.CASCADE, related_name="conservations_as", help_text="Dataset for the first gene."
    )
    dataset2 = models.ForeignKey(
        Dataset, on_delete=models.CASCADE, related_name="conservations2_as", help_text="Dataset for the second gene."
    )
    conservation_score = models.FloatField(help_text="Expression conservation score.")
    is_one_to_one = models.BooleanField(default=True, help_text="Whether the ortholog pair is one-to-one.")

    class Meta:
        """Meta options."""

        unique_together = [["gene", "gene2", "dataset", "dataset2"]]
        indexes = [
            models.Index(fields=["gene"]),
            models.Index(fields=["gene2"]),
        ]
        ordering = ["orthogroup"]
        verbose_name = "Expression conservation score"
        verbose_name_plural = "Expression conservation scores"

    def __str__(self):
        """String representation."""
        return f"{self.gene} - {self.gene2} ({self.orthogroup.name})"


class MetacellTypeSimilarity(models.Model):
    """Similarity scores between two metacell types."""

    metacelltype = models.ForeignKey(MetacellType, on_delete=models.CASCADE, related_name="source")
    metacelltype2 = models.ForeignKey(MetacellType, on_delete=models.CASCADE, related_name="target")

    samap_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    samap_gene_pairs = ArrayField(ArrayField(models.PositiveIntegerField(), size=2), null=True, blank=True)

    aucell_1to2 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    aucell_2to1 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    aucell_gene_pairs = ArrayField(ArrayField(models.PositiveIntegerField(), size=2), null=True, blank=True)

    pesci_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pesci_gene_pairs = ArrayField(ArrayField(models.PositiveIntegerField(), size=2), null=True, blank=True)

    class Meta:
        """Meta options."""

        unique_together = ["metacelltype", "metacelltype2"]
        verbose_name = "Metacell type similarity"
        verbose_name_plural = verbose_name

    def __str__(self):
        """String representation."""
        return (
            f"{self.metacelltype} ({self.metacelltype.dataset}) vs {self.metacelltype2} ({self.metacelltype2.dataset})"
        )


class DBVersion(models.Model):
    """Log of all database changes."""

    version = models.CharField(max_length=50, null=True, default=None, help_text="e.g., 2026.02.11")
    description = models.TextField(help_text="Notes on changes.")
    created = models.DateTimeField(auto_now_add=True, help_text="Timestamp when the version was created.")
    commit = models.CharField(
        max_length=40, null=True, default=None, help_text="Git commit hash associated with this change."
    )

    def get_short_commit(self, length=7):
        """Return abbreviated commit hash (first characters)."""
        return self.commit[:length] if self.commit else None

    class Meta:
        # Orders so the latest version is always first
        ordering = ["-created"]
        verbose_name = "Database Version Log"

        # Database-level constraint to require either version or git commit hash
        constraints = [
            models.CheckConstraint(
                condition=models.Q(version__isnull=False) | models.Q(commit__isnull=False),
                name="require_version_or_commit",
                violation_error_message="Either version or git commit hash must be provided.",
            ),
        ]

    def __str__(self):
        """String representation."""

        short_commit = self.get_short_commit()
        if self.version and short_commit:
            res = f"{self.version} ({short_commit})"
        elif self.version:
            res = self.version
        elif short_commit:
            res = short_commit
        return res
