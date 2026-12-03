"""
REST API serializers.
"""

from operator import attrgetter

from django.conf import settings
from django.db.models import Avg, Max, Min, StdDev, Sum
from drf_spectacular.utils import OpenApiExample, extend_schema_field, extend_schema_serializer
from rest_framework import serializers

from app import models

from .aggregates import PercentileCont


class MetaSerializer(serializers.ModelSerializer):
    """Species metadata serializer."""

    source = serializers.CharField(help_text="Metadata source.")

    class Meta:
        """Meta configuration."""

        model = models.Meta
        fields = ["key", "value", "source", "query_url"]


class SpeciesFileSerializer(serializers.ModelSerializer):
    """Species file serializer."""

    class Meta:
        """Meta configuration."""

        model = models.SpeciesFile
        fields = ["type", "file", "checksum"]


class DatasetFileSerializer(serializers.ModelSerializer):
    """Dataset file serializer."""

    class Meta:
        """Meta configuration."""

        model = models.DatasetFile
        fields = ["type", "file", "checksum"]


class SourceSerializer(serializers.ModelSerializer):
    """Source serializer."""

    class Meta:
        """Meta configuration."""

        model = models.Source
        exclude = ["id"]


class PublicationSerializer(serializers.ModelSerializer):
    """Publication serializer."""

    class Meta:
        """Meta configuration."""

        model = models.Publication
        exclude = ["id"]


class DBVersionSerializer(serializers.ModelSerializer):
    """Serializer for the database version log."""

    class Meta:
        """Meta configuration."""

        model = models.DBVersion
        fields = ["version", "description", "populated_at", "commit"]


class DatasetVersionToolSerializer(serializers.ModelSerializer):
    """Serializer for a tool that contributed to a dataset version."""

    class Meta:
        """Meta configuration."""

        model = models.DatasetVersionTool
        fields = ["name", "version"]


class DatasetVersionSerializer(serializers.ModelSerializer):
    """Serializer for a dataset version (ingestion history/provenance)."""

    dataset = serializers.CharField(source="dataset.slug", help_text="Dataset slug.")
    db_version = DBVersionSerializer(allow_null=True, help_text="Database version that populated the data.")
    tools = DatasetVersionToolSerializer(many=True, read_only=True, help_text="Tools that produced the data.")

    class Meta:
        """Meta configuration."""

        model = models.DatasetVersion
        fields = ["id", "dataset", "db_version", "description", "tools", "metadata", "created"]


class DatasetSerializer(serializers.ModelSerializer):
    """Dataset serializer."""

    publication = PublicationSerializer()
    species = serializers.CharField(source="species.scientific_name", help_text="Species name.")
    dataset = serializers.CharField(source="name", help_text="Dataset name.")
    dataset_html = serializers.CharField(source="get_html_link", help_text="HTML representation of the dataset.")
    files = DatasetFileSerializer(many=True, help_text="Supporting files.")
    species_common_name = serializers.CharField(source="species.common_name")
    species_image_url = serializers.CharField(source="species.image_url")
    species_description = serializers.CharField(source="species.description")
    species_meta = MetaSerializer(source="species.meta_set", many=True, help_text="Species metadata.")
    species_html = serializers.CharField(source="species.get_html_link")
    slug = serializers.CharField(help_text="Dataset slug.")
    version = DatasetVersionSerializer(read_only=True, allow_null=True, help_text="Dataset version.")

    class Meta:
        """Meta configuration."""

        model = models.Dataset
        fields = [
            "species",
            "dataset",
            "slug",
            "dataset_html",
            "description",
            "release",
            "files",
            "image_url",
            "publication",
            "order",
            "date_created",
            "date_updated",
            "version",
            "species_common_name",
            "species_html",
            "species_image_url",
            "species_description",
            "species_meta",
        ]


class CellTypeTreeNodeMarkerSerializer(serializers.ModelSerializer):
    """Precomputed marker gene statistics for a cell type tree node."""

    gene = serializers.CharField(source="gene.name", read_only=True)
    description = serializers.CharField(source="gene.description", read_only=True, allow_null=True)
    domains = serializers.StringRelatedField(source="gene.domains", many=True, read_only=True)
    genelists = serializers.StringRelatedField(source="gene.genelists", many=True, read_only=True)

    class Meta:
        """Meta configuration."""

        model = models.CellTypeTreeNodeMarker
        fields = [
            "gene",
            "description",
            "domains",
            "genelists",
            "p_value",
            "q_value",
            "avg_log2fc",
            "pct_1",
            "pct_2",
        ]


class CellTypeTreeNodeSerializer(serializers.ModelSerializer):
    """Cell type tree node metadata serializer."""

    markers = CellTypeTreeNodeMarkerSerializer(many=True, read_only=True)

    class Meta:
        """Meta configuration."""

        model = models.CellTypeTreeNode
        fields = ["node", "color", "significant", "markers"]


class CellTypeTreeSerializer(serializers.ModelSerializer):
    """Cell type tree and its node metadata serializer."""

    nodes = CellTypeTreeNodeSerializer(many=True, read_only=True)

    class Meta:
        """Meta configuration."""

        model = models.CellTypeTree
        fields = ["id", "newick", "nodes"]


class SpeciesSerializer(serializers.ModelSerializer):
    """Serializer for Species model."""

    meta = MetaSerializer(source="meta_set", many=True, help_text="Species metadata.")
    files = SpeciesFileSerializer(many=True, help_text="Supporting files.")
    datasets = DatasetSerializer(many=True, help_text="Available datasets for the species.")
    html = serializers.CharField(source="get_html_link")

    class Meta:
        """Meta configuration."""

        model = models.Species
        fields = [
            "common_name",
            "scientific_name",
            "html",
            "description",
            "image_url",
            "meta",
            "files",
            "datasets",
        ]


class SummaryStatsSerializer(serializers.ModelSerializer):
    """Serializer for summary statistics model."""

    min = serializers.FloatField(help_text="Minimum value.")
    q1 = serializers.FloatField(help_text="First quartile (Q1) value.")
    avg = serializers.FloatField(help_text="Average value.")
    median = serializers.FloatField(help_text="Median value.")
    q3 = serializers.FloatField(help_text="Third quartile (Q3) value.")
    max = serializers.FloatField(help_text="Maximum value.")
    stddev = serializers.FloatField(help_text="Standard deviation.")

    class Meta:
        """Meta configuration."""

        model = models.Dataset
        fields = ["min", "q1", "avg", "median", "q3", "max", "stddev"]


class DatasetQualityControlSerializer(serializers.ModelSerializer):
    """Dataset quality control serializer."""

    type = serializers.CharField(source="metric.type", help_text="Quality control type.")
    metric = serializers.CharField(source="metric.name", help_text="Quality control metric.")
    description = serializers.CharField(source="metric.description", help_text="Quality control description.")

    class Meta:
        """Meta configuration."""

        model = models.DatasetQualityControl
        fields = ["type", "metric", "description", "value"]


class StatsSerializer(serializers.ModelSerializer):
    """Statistics serializer."""

    species = serializers.CharField(source="species.scientific_name", help_text="Species scientific name.")
    dataset = serializers.CharField(source="name", help_text="Dataset name.")
    cells = serializers.SerializerMethodField(help_text="Number of cells.")
    metacells = serializers.SerializerMethodField(help_text="Number of metacells.")
    umis = serializers.SerializerMethodField(help_text="Number of unique molecular identifiers (UMIs).")
    genes = serializers.SerializerMethodField(help_text="Number of genes.")

    umis_per_metacell = serializers.SerializerMethodField(help_text="Summary statistics on UMIs per metacell.")
    cells_per_metacell = serializers.SerializerMethodField(help_text="Summary statistics on cells per metacell.")

    qc_metrics = DatasetQualityControlSerializer(source="qc.all", many=True, help_text="Quality control metrics.")

    class Meta:
        """Meta configuration."""

        model = models.Dataset
        fields = [
            "species",
            "dataset",
            "genes",
            "cells",
            "metacells",
            "umis",
            "umis_per_metacell",
            "cells_per_metacell",
            "qc_metrics",
        ]

    def get_metacell_counts(self, obj):
        """Return metacell counts for the dataset."""
        return models.MetacellCount.objects.filter(metacell__dataset=obj.id)

    def get_cells(self, obj) -> int:
        """Return number of single cells in the dataset."""
        return models.SingleCell.objects.filter(dataset=obj.id).count()

    def get_metacells(self, obj) -> int:
        """Return number of metacells in the dataset."""
        return models.Metacell.objects.filter(dataset=obj.id).count()

    def get_umis(self, obj) -> int:
        """Return sum of UMIs in the dataset."""
        res = self.get_metacell_counts(obj).aggregate(Sum("umis")).values()
        return next(iter(res))

    def get_genes(self, obj) -> int:
        """Return total number of genes in the dataset."""
        return models.Gene.objects.filter(species__datasets=obj.id).count()

    def calculate_stats(self, obj, field):
        """Calculate statistical summary for a given field."""
        counts = self.get_metacell_counts(obj)

        stats = counts.aggregate(
            min=Min(field),
            q1=PercentileCont(field, percentile=0.25),
            avg=Avg(field),
            median=PercentileCont(field, percentile=0.50),
            q3=PercentileCont(field, percentile=0.75),
            max=Max(field),
            stddev=StdDev(field),
        )
        return stats

    @extend_schema_field(SummaryStatsSerializer)
    def get_cells_per_metacell(self, obj) -> int:
        """Return statistical summary of cells per metacell."""
        return self.calculate_stats(obj, "cells")

    @extend_schema_field(SummaryStatsSerializer)
    def get_umis_per_metacell(self, obj) -> int:
        """Return statistical summary of UMIs per metacell."""
        return self.calculate_stats(obj, "umis")


class GeneSerializer(serializers.ModelSerializer):
    """Gene serializer."""

    gene = serializers.CharField(source="name", help_text="Gene name.")
    species = serializers.CharField(required=False, help_text="Species.")
    species_image_url = serializers.CharField(
        source="species.image_url", required=False, help_text="Species image URL."
    )
    genelists = serializers.StringRelatedField(many=True, help_text="Gene lists.")
    domains = serializers.StringRelatedField(many=True, help_text="Protein domains.")
    orthogroups = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field="name", help_text="Gene orthogroups."
    )

    class Meta:
        """Meta configuration."""

        model = models.Gene
        fields = [
            "species",
            "species_image_url",
            "gene",
            "description",
            "domains",
            "genelists",
            "orthogroups",
        ]

    def __init__(self, *args, **kwargs):
        """Object initializer."""

        # Do not show 'species' in result if filtered in query params
        if "context" in kwargs and "request" in kwargs["context"]:
            species = kwargs["context"]["request"].GET.get("species", None)

            if species:
                self.fields.pop("species")
                self.fields.pop("species_image_url")

        super().__init__(*args, **kwargs)


class GeneNoSpeciesSerializer(GeneSerializer):
    """Gene serializer without returning species."""

    species = None

    class Meta(GeneSerializer.Meta):
        """Meta configuration."""

        fields = [f for f in GeneSerializer.Meta.fields if f not in ("species", "species_image_url")]


class GeneRequestSerializer(serializers.ModelSerializer):
    """Gene request serializer."""

    genes = serializers.ListField(
        child=serializers.CharField(),
        help_text=(
            "Comma-separated list of [genes](#/operations/genes_list), "
            "[gene lists](#/operations/gene_lists_list), "
            "[domains](#/operations/domains_list) to retrieve data for. "
            "If not provided, data is returned for all genes."
        ),
    )

    class Meta:
        """Meta configuration."""

        model = models.Gene
        fields = ["genes"]


class DomainSerializer(serializers.ModelSerializer):
    """Protein domain serializer."""

    gene_count = serializers.IntegerField(required=False)

    class Meta:
        """Meta configuration."""

        model = models.Domain
        fields = ["name", "description", "gene_count"]


class GeneListSerializer(serializers.ModelSerializer):
    """Gene list serializer."""

    gene_count = serializers.SerializerMethodField(required=False)

    def get_gene_count(self, obj) -> int:
        """Return number of genes in gene list."""

        request = self.context.get("request")
        species = self.context.get("species")
        if species is None and request:
            species = request.query_params.get("species")

        genes = obj.genes
        if species:
            genes = genes.filter(species__scientific_name=species)

        return genes.count()

    class Meta:
        """Meta configuration."""

        model = models.GeneList
        fields = ["name", "description", "gene_count"]


class GeneModuleSerializer(serializers.ModelSerializer):
    """Gene module serializer."""

    dataset = serializers.CharField(source="dataset.slug", help_text="Dataset slug.")
    module = serializers.CharField(source="name", help_text="Gene module name.")
    dataset_label = serializers.CharField(source="dataset.get_label", help_text="Dataset label.")
    image_url = serializers.CharField(source="dataset.get_image_url", help_text="Dataset image URL.")
    gene_count = serializers.IntegerField(source="genes.count", help_text="Number of genes in gene module.")
    gene_hubs = serializers.SerializerMethodField(help_text="Top 5 genes ordered by membership score.")
    top_tf = serializers.SerializerMethodField(help_text="Top 5 transcription factors ordered by membership score.")

    def _get_gene_names(self, genes) -> list[str]:
        return [each.gene.name for each in genes]

    def get_gene_hubs(self, obj) -> list[str]:
        return self._get_gene_names(obj.get_gene_hubs())

    def get_top_tf(self, obj) -> list[str]:
        return self._get_gene_names(obj.get_top_transcription_factors())

    class Meta:
        """Meta configuration."""

        model = models.GeneModule
        fields = ["dataset", "module", "dataset_label", "image_url", "gene_count", "top_tf", "gene_hubs"]


class GeneModuleMembershipSerializer(serializers.ModelSerializer):
    """Gene module membership serializer."""

    gene = serializers.CharField(help_text="Gene name.")
    module = serializers.CharField(help_text="Gene module name.")
    dataset = serializers.CharField(source="module.dataset.slug", help_text="Dataset slug.")
    score = serializers.CharField(
        source="membership_score",
        help_text=("Module membership score. Measures gene-module association: 0 → weak, 1 → strong."),
    )

    class Meta:
        """Meta configuration."""

        model = models.GeneModuleMembership
        fields = ["dataset", "module", "gene", "score"]


class GeneModuleSimilaritySerializer(serializers.Serializer):
    """Gene module similarity serializer."""

    dataset = serializers.CharField(help_text="Reference dataset slug.")
    module = serializers.CharField(help_text="Reference gene module name.")
    dataset2 = serializers.CharField(help_text="Comparison dataset slug.")
    module2 = serializers.CharField(help_text="Comparison gene module name.")

    similarity = serializers.FloatField(help_text="Jaccard similarity index ( shared / union ).")

    shared_genes_module = serializers.IntegerField(help_text="Number of shared genes in reference gene module.")
    shared_genes_module2 = serializers.IntegerField(help_text="Number of shared genes in comparison gene module.")
    unique_genes_module = serializers.IntegerField(help_text="Number of unique genes in reference gene module.")
    unique_genes_module2 = serializers.IntegerField(help_text="Number of unique genes in comparison gene module.")


class GeneModuleSimilarityGeneSerializer(GeneSerializer):
    """Gene module similarity genes serializer."""

    dataset = serializers.CharField(help_text="Dataset slug.")
    module = serializers.CharField(help_text="Gene module name.")
    overlap = serializers.CharField(help_text="Category of overlap: unique to one module or shared between both.")

    class Meta:
        """Meta configuration."""

        model = models.Gene
        fields = [
            "overlap",
            "dataset",
            "module",
            "gene",
            "description",
            "domains",
            "genelists",
            "orthogroups",
        ]


class GeneModuleEigengeneSerializer(serializers.ModelSerializer):
    """Gene module eigengene serializer."""

    metacell_name = serializers.CharField(source="metacell.name", default=None, help_text="Metacell name.")
    metacell_type = serializers.CharField(
        source="metacell.type.name", default=None, allow_null=True, help_text="Metacell type."
    )
    metacell_color = serializers.CharField(
        source="metacell.type.color", default=None, allow_null=True, help_text="Metacell color."
    )
    metacell_order = serializers.IntegerField(
        source="metacell.order", allow_null=True, help_text="Position of the metacell in heatmap ordering."
    )

    module = serializers.CharField(help_text="Gene module name.")
    dataset = serializers.CharField(source="module.dataset.slug", help_text="Dataset slug.")
    eigengene_value = serializers.CharField(help_text="Eigengene value.")

    class Meta:
        """Meta configuration."""

        model = models.GeneModuleEigengene
        fields = [
            "dataset",
            "module",
            "metacell_name",
            "metacell_type",
            "metacell_color",
            "metacell_order",
            "eigengene_value",
        ]


class BaseExpressionSerializer(serializers.ModelSerializer):
    """Base class to display gene expression for single cell and metacell serializers."""

    # Show expression data for a given gene
    expression_fields = ["gene_name", "umi_raw", "umifrac", "fold_change"]
    gene_name = serializers.SerializerMethodField(required=False)
    umi_raw = serializers.SerializerMethodField(required=False)
    umifrac = serializers.SerializerMethodField(required=False)

    def __init__(self, *args, **kwargs):
        """Object initializer."""

        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if not (request and request.query_params.get("gene")):
            for field in self.expression_fields:
                self.fields.pop(field, None)

    def get_expression_value(self, obj, field):
        """Retrieve field from gene expression data (e.g., umi_raw)."""

        gene = self.context["request"].GET.get("gene")
        if gene and obj.gene_expression:
            return attrgetter(field)(obj.gene_expression[0])
        return None

    def get_gene_name(self, obj):
        """Return gene name."""
        return self.context["request"].GET.get("gene")

    def get_umi_raw(self, obj):
        """Return raw UMI."""
        return self.get_expression_value(obj, "umi_raw")

    def get_umifrac(self, obj):
        """Return UMI fraction."""
        return self.get_expression_value(obj, "umifrac")

    def get_fold_change(self, obj):
        """Return fold-change value."""
        return self.get_expression_value(obj, "fold_change")


class SingleCellSerializer(BaseExpressionSerializer):
    """Single cell serializer."""

    # Default is null for single cells with no metacell
    metacell_name = serializers.CharField(
        source="metacell.name", default=None, allow_null=True, help_text="Metacell name."
    )
    metacell_type = serializers.CharField(
        source="metacell.type.name", default=None, allow_null=True, help_text="Cell type."
    )
    metacell_color = serializers.CharField(
        source="metacell.type.color", default=None, allow_null=True, help_text="Color associated with cell type."
    )

    class Meta:
        """Meta configuration."""

        model = models.SingleCell
        fields = [
            "name",
            "x",
            "y",
            "cytotrace",
            "median_umis",
            "metacell_name",
            "metacell_type",
            "metacell_color",
            "gene_name",
            "umifrac",
        ]

        extra_kwargs = {
            "name": {"help_text": "Unique identifier."},
            "x": {"help_text": "X coordinate in the embedding."},
            "y": {"help_text": "Y coordinate in the embedding."},
            "cytotrace": {
                "help_text": (
                    "[CytoTRACE](https://github.com/gunsagargulati/CytoTRACE) estimates "
                    "developmental potential: 0 → more differentiated, 1 → less differentiated."
                )
            },
            "median_umis": {"help_text": "Median number of Unique Molecular Identifiers (UMIs)."},
            "gene_name": {"help_text": "Name of the queried gene."},
            "umifrac": {
                "help_text": "Fraction of Unique Molecular Identifiers (UMIs) corresponding to the queried gene."
            },
        }

    def get_umifrac(self, obj):
        """Return UMI fraction."""
        cell_name = obj.name
        expression_dictionary = self.context["expression_dictionary"]
        return expression_dictionary.get(cell_name, None)


class MetacellSerializer(BaseExpressionSerializer):
    """Metacell serializer."""

    type = serializers.CharField(source="type.name", allow_null=True, help_text="Metacell type.", required=False)
    color = serializers.CharField(
        source="type.color", allow_null=True, help_text="Color of metacell type.", required=False
    )

    # Show expression for a given gene
    fold_change = serializers.SerializerMethodField(required=False)

    class Meta:
        """Meta configuration."""

        model = models.Metacell
        fields = [
            "name",
            "x",
            "y",
            "cytotrace",
            "median_umis",
            "order",
            "type",
            "color",
            "gene_name",
            "fold_change",
            "umifrac",
            "umi_raw",
        ]

        extra_kwargs = {
            "name": {"help_text": "Unique identifier."},
            "x": {"help_text": "X coordinate in the embedding."},
            "y": {"help_text": "Y coordinate in the embedding."},
            "cytotrace": {
                "help_text": (
                    "[CytoTRACE](https://github.com/gunsagargulati/CytoTRACE) estimates "
                    "developmental potential: 0 → more differentiated, 1 → less differentiated."
                )
            },
            "median_umis": {"help_text": "Median number of Unique Molecular Identifiers (UMIs)."},
            "order": {"help_text": "Position of the metacell in heatmap ordering."},
            "gene_name": {"help_text": "Name of the queried gene."},
            "umifrac": {
                "help_text": "Fraction of Unique Molecular Identifiers (UMIs) corresponding to the queried gene."
            },
        }


class MetacellEdgeSerializer(serializers.ModelSerializer):
    """Metacell edge serializer."""

    metacell = serializers.CharField(source="metacell.name")
    metacell_x = serializers.FloatField(source="metacell.x")
    metacell_y = serializers.FloatField(source="metacell.y")
    metacell2 = serializers.CharField(source="metacell2.name")
    metacell2_x = serializers.FloatField(source="metacell2.x")
    metacell2_y = serializers.FloatField(source="metacell2.y")

    class Meta:
        """Meta configuration."""

        model = models.MetacellEdge
        fields = [
            "metacell",
            "metacell_x",
            "metacell_y",
            "metacell2",
            "metacell2_x",
            "metacell2_y",
            "weight",
        ]


class MetacellCountSerializer(serializers.ModelSerializer):
    """Metacell count serializer."""

    metacell = serializers.CharField(source="metacell.name")
    metacell_type = serializers.CharField(source="metacell.type.name", allow_null=True)
    metacell_color = serializers.CharField(source="metacell.type.color", allow_null=True)
    metacell_order = serializers.IntegerField(
        source="metacell.order", allow_null=True, help_text="Position of the metacell in heatmap ordering."
    )

    cells = serializers.IntegerField(help_text="Cell count.")
    umis = serializers.IntegerField(help_text="UMI count.")

    class Meta:
        """Meta configuration."""

        model = models.MetacellCount
        fields = ["metacell", "metacell_type", "metacell_color", "metacell_order", "cells", "umis"]


class SingleCellGeneExpressionSerializer(serializers.ModelSerializer):
    """Serializer for gene expression per single cell."""

    gene = serializers.CharField(help_text="Gene name.")
    single_cell = serializers.CharField(help_text="Cell name.")
    umifrac = serializers.DecimalField(
        help_text="Gene expression value (UMI fraction).", max_digits=8, decimal_places=3
    )

    class Meta:
        """Meta configuration."""

        model = models.SingleCellGeneExpression
        exclude = ["id", "dataset"]


class MetacellGeneExpressionSerializer(serializers.ModelSerializer):
    """Serializer for gene expression for each metacell."""

    log2_fold_change = serializers.FloatField(required=False)

    gene_name = serializers.CharField(source="gene.name")
    gene_description = serializers.CharField(source="gene.description")
    gene_domains = serializers.StringRelatedField(source="gene.domains", many=True)

    metacell_name = serializers.CharField(source="metacell.name")
    metacell_type = serializers.CharField(source="metacell.type.name", allow_null=True)
    metacell_color = serializers.CharField(source="metacell.type.color", allow_null=True)
    metacell_order = serializers.IntegerField(
        source="metacell.order", allow_null=True, help_text="Position of the metacell in heatmap ordering."
    )

    class Meta:
        """Meta configuration."""

        model = models.MetacellGeneExpression
        exclude = ["dataset", "id", "gene", "metacell"]


class DatasetMetacellGeneExpressionSerializer(MetacellGeneExpressionSerializer):
    """Serializer for gene expression for each metacell (returned per dataset)."""

    dataset = serializers.CharField(source="dataset.slug")

    gene_name = None
    gene_description = None
    gene_domains = None

    class Meta:
        """Meta configuration."""

        model = MetacellGeneExpressionSerializer.Meta.model
        exclude = ["id", "gene", "metacell"]


class CorrelatedGenesSerializer(serializers.ModelSerializer):
    """Serializer for correlated genes."""

    gene = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    domains = serializers.SerializerMethodField()
    spearman = serializers.FloatField()
    pearson = serializers.FloatField()

    class Meta:
        """Meta configuration."""

        model = models.GeneCorrelation
        exclude = ["dataset", "id", "gene2"]

    def get_non_selected_gene(self, obj):
        """Return non-selected gene."""

        selected = self.context["request"].query_params.get("gene")
        # Return the gene that was not selected in the input
        return obj.gene2 if obj.gene.name == selected else obj.gene

    def get_gene(self, obj) -> str:
        """Return gene name from non-selected gene."""

        gene = self.get_non_selected_gene(obj)
        return gene.name

    def get_description(self, obj) -> str:
        """Return gene description from non-selected gene."""

        gene = self.get_non_selected_gene(obj)
        return gene.description

    def get_domains(self, obj) -> list[str]:
        """Return domains from non-selected gene."""

        gene = self.get_non_selected_gene(obj)
        return [domain.name for domain in gene.domains.all()]


class MetacellMarkerSerializer(serializers.ModelSerializer):
    """Serializer for metacell markers."""

    # Parse name of domains and gene lists
    domains = serializers.StringRelatedField(many=True)
    genelists = serializers.StringRelatedField(many=True)

    bg_sum_umi = serializers.FloatField()
    fg_sum_umi = serializers.FloatField()
    umi_perc = serializers.FloatField()
    fg_mean_fc = serializers.FloatField()
    fg_median_fc = serializers.FloatField()

    class Meta:
        """Meta configuration."""

        model = models.Gene
        exclude = ["species", "correlations"]


class OrthologSerializer(serializers.ModelSerializer):
    """Ortholog gene serializer."""

    species = serializers.CharField()

    gene_name = serializers.CharField(source="gene.name")
    gene_description = serializers.CharField(source="gene.description")
    gene_domains = serializers.StringRelatedField(source="gene.domains", many=True)
    gene_slug = serializers.CharField(source="gene.slug")

    expression = DatasetMetacellGeneExpressionSerializer(source="gene.mge", many=True, required=False)

    class Meta:
        """Meta configuration."""

        model = models.Ortholog
        exclude = ["id", "gene"]

    def __init__(self, *args, **kwargs):
        """Object initializer."""

        show_expression = kwargs["context"]["request"].GET.get("expression", "false") == "true"
        if not show_expression:
            self.fields.pop("expression")
        super().__init__(*args, **kwargs)

    def to_representation(self, instance):
        """Return object representation."""
        data = super().to_representation(instance)

        # Split expression by dataset
        if self.fields.get("expression"):
            all_datasets = {d.slug: d for d in models.Dataset.objects.all()}

            dataset_expr = {}
            dataset_dict = {}
            for item in data["expression"]:
                dataset = item.pop("dataset")
                if dataset not in dataset_dict:
                    dataset_dict[dataset] = all_datasets[dataset]
                dataset_expr.setdefault(dataset, []).append(item)

            # Add dataset information
            data["datasets"] = DatasetSerializer(list(dataset_dict.values()), many=True).data

            # Sort datasets by their order
            data["datasets"].sort(key=lambda x: x["order"])
            ordered_keys = [d["slug"] for d in data["datasets"]]
            data["expression"] = {k: dataset_expr[k] for k in ordered_keys}
        return data


class OrthologCountSerializer(serializers.ModelSerializer):
    """Serializer for ortholog count."""

    species = serializers.CharField(source="species__scientific_name")
    gene_count = serializers.IntegerField(source="count")

    class Meta:
        """Meta configuration."""

        model = models.Ortholog
        fields = ["species", "gene_count"]


class MetacellTypeSimilaritySerializer(serializers.ModelSerializer):
    """Serializer to fetch metacell similarity scores."""

    dataset = serializers.SerializerMethodField()
    dataset2 = serializers.SerializerMethodField()
    metacell_type = serializers.SerializerMethodField()
    metacell2_type = serializers.SerializerMethodField()
    metacell_color = serializers.SerializerMethodField()
    metacell2_color = serializers.SerializerMethodField()
    samap_score = serializers.FloatField()
    samap_gene_pairs = serializers.SerializerMethodField()
    pesci_score = serializers.FloatField()
    pesci_gene_pairs = serializers.SerializerMethodField()
    aucell_1to2 = serializers.SerializerMethodField()
    aucell_2to1 = serializers.SerializerMethodField()
    aucell_gene_pairs = serializers.SerializerMethodField()

    class Meta:
        """Meta configuration."""

        model = models.MetacellTypeSimilarity
        fields = [
            "dataset",
            "metacell_type",
            "metacell_color",
            "dataset2",
            "metacell2_type",
            "metacell2_color",
            "samap_score",
            "samap_gene_pairs",
            "pesci_score",
            "pesci_gene_pairs",
            "aucell_1to2",
            "aucell_2to1",
            "aucell_gene_pairs",
        ]

    def _get_metacell_types(self, obj):
        """Return metacell types."""
        # Swap datasets according to input
        if getattr(obj, "order_flag", 0) == 1:
            return obj.metacelltype2, obj.metacelltype
        return obj.metacelltype, obj.metacelltype2

    def get_dataset(self, obj) -> str:
        """Return dataset for metacell 1."""
        return self._get_metacell_types(obj)[0].dataset.slug

    def get_dataset2(self, obj) -> str:
        """Return dataset for metacell 2."""
        return self._get_metacell_types(obj)[1].dataset.slug

    def get_metacell_type(self, obj) -> str:
        """Return metacell type for metacell 1."""
        return self._get_metacell_types(obj)[0].name

    def get_metacell2_type(self, obj) -> str:
        """Return metacell type for metacell 2."""
        return self._get_metacell_types(obj)[1].name

    def get_metacell_color(self, obj) -> str:
        """Return metacell color for metacell 1."""
        return self._get_metacell_types(obj)[0].color

    def get_metacell2_color(self, obj) -> str:
        """Return metacell color for metacell 2."""
        return self._get_metacell_types(obj)[1].color

    def _resolve_gene_pairs(self, obj, raw_pairs):
        if not raw_pairs:
            return None

        gene_ids = {gene_id for pair in raw_pairs for gene_id in pair}
        genes = dict(models.Gene.objects.filter(id__in=gene_ids).values_list("id", "name"))

        reverse = getattr(obj, "order_flag", 0) == 1
        return [[genes[b], genes[a]] if reverse else [genes[a], genes[b]] for a, b in raw_pairs]

    def get_samap_gene_pairs(self, obj) -> list[list[str]] | None:
        return self._resolve_gene_pairs(obj, obj.samap_gene_pairs)

    def get_pesci_gene_pairs(self, obj) -> list[list[str]] | None:
        return self._resolve_gene_pairs(obj, obj.pesci_gene_pairs)

    def get_aucell_gene_pairs(self, obj) -> list[list[str]] | None:
        return self._resolve_gene_pairs(obj, obj.aucell_gene_pairs)

    def _get_aucell_scores(self, obj):
        """Return AUCell scores with direction corrected for reversed datasets."""
        scores = [obj.aucell_1to2, obj.aucell_2to1]
        if getattr(obj, "order_flag", 0) == 1:
            scores.reverse()
        return scores

    def get_aucell_1to2(self, obj) -> float | None:
        """Return AUCell score from dataset to dataset2."""
        return self._get_aucell_scores(obj)[0]

    def get_aucell_2to1(self, obj) -> float | None:
        """Return AUCell score from dataset2 to dataset."""
        return self._get_aucell_scores(obj)[1]


class GeneSearchSerializer(serializers.Serializer):
    """Serializer for gene search."""

    gene_lists = GeneListSerializer(many=True)
    gene_modules = GeneModuleSerializer(many=True)
    domains = DomainSerializer(many=True)
    genes = GeneSerializer(many=True)


@extend_schema_serializer(
    examples=[
        OpenApiExample(
            "Single query",
            value={
                "sequences": "MSIWFSIAILSVLVPFVQLTPIRPRS",
                "type": "aminoacids",
                "species": "Trichoplax adhaerens",
            },
        ),
        OpenApiExample(
            "Multiple queries",
            value={
                "sequences": (
                    ">Query_1\\nMSLIRNYNYHLRSASLANASQLDT\\n>Query_2\\nMDSSTDIPCNCVEILTA\\n>Query_3\\nMDSLTDRPCNYVEILTA"
                ),
                "type": "aminoacids",
                "species": "Trichoplax adhaerens",
            },
        ),
    ]
)
class AlignRequestSerializer(serializers.Serializer):
    """Serializer for sequence alignment request."""

    sequences = serializers.CharField(
        required=True,
        help_text=(f"The FASTA sequences to query (maximum of {settings.MAX_ALIGNMENT_SEQS} sequences)."),
    )
    type = serializers.ChoiceField(
        choices=("aminoacids", "nucleotides"),
        required=True,
        help_text=(
            "The monomers used in the sequences: either <kbd>aminoacids</kbd> "
            "for proteins (default) or <kbd>nucleotides</kbd> for DNA/RNA."
        ),
    )
    species = serializers.CharField(
        required=True, help_text="The [species' scientific name](#/operations/species_list)."
    )


class AlignResponseSerializer(serializers.Serializer):
    """Serializer for sequence alignment response."""

    query = serializers.CharField(help_text="ID of the query sequence.")
    target = serializers.CharField(help_text="ID of the hit sequence.")
    identity = serializers.FloatField(help_text="Percentage of identity between query and hit sequences.")
    length = serializers.IntegerField(help_text="Length of the alignment.")
    mismatch = serializers.IntegerField(help_text="Number of mismatches in the alignment.")
    gaps = serializers.IntegerField(help_text="Number of gaps in the alignment.")
    query_start = serializers.IntegerField(help_text="Start position of the query sequence in the alignment.")
    query_end = serializers.IntegerField(help_text="End position of the query sequence in the alignment.")
    target_start = serializers.IntegerField(help_text="Start position of the hit sequence in the alignment.")
    target_end = serializers.IntegerField(help_text="End position of the hit sequence in the alignment.")
    e_value = serializers.FloatField(help_text="Statistical significance.")
    bit_score = serializers.FloatField(help_text="Alignment quality.")


@extend_schema_serializer(
    examples=[
        OpenApiExample(
            "Example",
            value={
                "dataset": "amphimedon-queenslandica-adult",
                "qvalue": 0.05,
                "genes": ["Aque_Aqu2.1.19027_001", "Aque_Aqu2.1.23371_001", "Aque_Aqu2.1.23228_001"],
            },
        ),
    ]
)
class EnrichmentAnalysisRequestSerializer(serializers.Serializer):
    """Filter set for enrichment analysis."""

    dataset = serializers.CharField(help_text="The [dataset's slug](#/operations/datasets_list).")
    qvalue = serializers.FloatField(help_text="Adjusted p-value threshold. `0.05` by default.", required=False)
    obsolete = serializers.BooleanField(
        required=False,
        default=False,
        help_text="If true, obsolete terms will be included in the analysis.",
    )
    genes = serializers.ListField(
        child=serializers.CharField(),
        required=True,
        help_text=(
            "Comma-separated list of [genes](#/operations/genes_list), "
            "[gene lists](#/operations/gene_lists_list), "
            "[gene modules](#/operations/modules_list), "
            "[domains](#/operations/domains_list) to retrieve data for. "
            "If not provided, data is returned for all genes."
        ),
    )


class EnrichmentCountsMixin:
    """Shared enrichment count methods."""

    def _get_ratio(self, obj):
        if not hasattr(obj, "_ratio"):
            obj._ratio = {
                "study": obj.ratio_in_study,
                "pop": obj.ratio_in_pop,
            }
        return obj._ratio

    def get_query_hit_count(self, obj) -> int:
        return self._get_ratio(obj)["study"][0]

    def get_query_count(self, obj) -> int:
        return self._get_ratio(obj)["study"][1]

    def get_background_hit_count(self, obj) -> int:
        return self._get_ratio(obj)["pop"][0]

    def get_background_count(self, obj) -> int:
        return self._get_ratio(obj)["pop"][1]


class GOEnrichmentResponseSerializer(EnrichmentCountsMixin, serializers.Serializer):
    """Serializer for GO enrichment analysis response."""

    namespace = serializers.CharField(
        help_text="`BP` for biological process, `MF` for molecular function, `CC` for cellular component.", source="NS"
    )
    term = serializers.CharField(help_text="Term ID.", source="GO")
    name = serializers.CharField(help_text="Term name.")
    fold_enrichment = serializers.FloatField(help_text="Fold enrichment: >1 indicates enrichment, <1 depletion.")

    depth = serializers.IntegerField(
        help_text="Hierarchy depth: higher for more specific terms.", source="goterm.depth"
    )
    is_obsolete = serializers.BooleanField(
        source="goterm.is_obsolete",
        required=False,
        help_text=(
            "Whether the term is obsolete."
            "Obsolete terms are excluded from the analysis by default unless `obsolete = true`."
        ),
    )

    pvalue = serializers.FloatField(help_text="Statistical significance (uncorrected).", source="p_uncorrected")
    qvalue = serializers.FloatField(help_text="Statistical significance (Bonferroni).", source="get_pvalue")

    query_hit_count = serializers.SerializerMethodField(help_text="Number of input genes associated with the term.")
    query_count = serializers.SerializerMethodField(help_text="Total number of input genes.")
    background_hit_count = serializers.SerializerMethodField(
        help_text="Number of background genes associated with the term."
    )
    background_count = serializers.SerializerMethodField(help_text="Total number of background genes.")

    genes = serializers.ListField(
        child=serializers.CharField(),
        help_text="Name of input genes associated with the term.",
        source="study_items",
    )

    similarity_coords = serializers.ListField(
        child=serializers.FloatField(),
        help_text=(
            "GO term semantic similarity coordinates. "
            "Computed from a distance matrix of pairwise GO term similarities. "
            "The matrix is transformed using MDS (Multi-Dimensional Scaling)."
        ),
        source="semantic_sim_coords",
    )

    def to_representation(self, instance):
        data = super().to_representation(instance)

        # Avoid showing obsolete if not loading obsolete terms
        if not self.context.get("obsolete"):
            data.pop("is_obsolete", None)

        return data


class PfamEnrichmentResponseSerializer(EnrichmentCountsMixin, serializers.Serializer):
    """Serializer for Pfam enrichment analysis response."""

    namespace = serializers.CharField(help_text="`Pfam` for Pfam domains.", source="NS")
    term = serializers.CharField(help_text="Pfam domain name.")
    name = serializers.CharField(help_text="Pfam domain name.")
    fold_enrichment = serializers.FloatField(
        help_text="Fold enrichment: >1 indicates enrichment, <1 depletion."
    )

    pvalue = serializers.FloatField(help_text="Statistical significance (uncorrected).", source="p_uncorrected")
    qvalue = serializers.FloatField(help_text="Statistical significance (Bonferroni).", source="get_pvalue")

    query_hit_count = serializers.SerializerMethodField(
        help_text="Number of input genes associated with the domain."
    )
    query_count = serializers.SerializerMethodField(help_text="Total number of input genes.")
    background_hit_count = serializers.SerializerMethodField(
        help_text="Number of background genes associated with the domain."
    )
    background_count = serializers.SerializerMethodField(help_text="Total number of background genes.")

    genes = serializers.ListField(
        child=serializers.CharField(),
        help_text="Name of input genes associated with the domain.",
        source="study_items",
    )


class EnrichmentAnalysisResponseSerializer(serializers.Serializer):
    """Serializer for GO and Pfam enrichment analysis response."""

    go = GOEnrichmentResponseSerializer(many=True, help_text="GO enrichment results.")
    pfam = PfamEnrichmentResponseSerializer(many=True, help_text="Pfam domain enrichment results.")


class ExpressionConservationSerializer(serializers.ModelSerializer):
    """Serializer for ortholog expression conservation."""

    gene = serializers.SerializerMethodField(help_text="Ortholog gene symbol.")
    description = serializers.SerializerMethodField(help_text="Ortholog description.")
    domains = serializers.SerializerMethodField(help_text="Ortholog domains.")
    dataset = serializers.SerializerMethodField(help_text="Dataset slug associated with the ortholog.")
    dataset_link = serializers.SerializerMethodField(help_text="HTML link for the dataset.")
    conservation_score = serializers.FloatField(help_text="Expression conservation score.")
    is_one_to_one = serializers.BooleanField(help_text="Whether the ortholog pair is one-to-one.")

    class Meta:
        """Meta configuration."""

        model = models.ExpressionConservation
        fields = [
            "gene",
            "description",
            "domains",
            "dataset",
            "dataset_link",
            "conservation_score",
            "is_one_to_one",
        ]

    def _is_reference(self, obj):
        ref_gene = self.context["request"].query_params.get("gene")
        return ref_gene and obj.gene.name == ref_gene

    def _get_ortholog_gene(self, obj):
        return obj.gene2 if self._is_reference(obj) else obj.gene

    def _get_ortholog_dataset(self, obj):
        return obj.dataset2 if self._is_reference(obj) else obj.dataset

    def get_gene(self, obj) -> str:
        return self._get_ortholog_gene(obj).name

    def get_description(self, obj) -> str:
        return self._get_ortholog_gene(obj).description

    def get_domains(self, obj) -> list[str]:
        return [domain.name for domain in self._get_ortholog_gene(obj).domains.all()]

    def get_dataset(self, obj) -> str:
        return self._get_ortholog_dataset(obj).slug

    def get_dataset_link(self, obj) -> str:
        return self._get_ortholog_dataset(obj).get_inline_html_link()
