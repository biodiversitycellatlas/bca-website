"""REST API views."""

import logging
import os
import subprocess  # nosec B603, B404
import tempfile
from urllib.parse import unquote_plus

from django.conf import settings
from django.contrib.postgres.search import TrigramStrictWordSimilarity
from django.db.models import Case, Count, F, IntegerField, Prefetch, Q, Value, When
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from app import models
from app.managers import ExpressionDataManager

from . import filters, serializers, services
from .utils import fetch_genes_with_relations, get_enum_description, get_path_param, parse_species_dataset

logger = logging.getLogger(__name__)


class BaseReadOnlyModelViewSet(viewsets.ReadOnlyModelViewSet):
    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        # Skip the original retrieve behavior
        raise NotImplementedError("This method was not implemented.")


@extend_schema(
    summary="List species",
    tags=["Species"],
    parameters=[
        OpenApiParameter(
            "q",
            str,
            description="Query string to filter results. The string will be searched and "
            + "ranked across species' common name, scientific name and metadata.",
            examples=[OpenApiExample("Example", value="mouse")],
        )
    ],
)
class SpeciesViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = models.Species.objects.prefetch_related("meta_set")
    serializer_class = serializers.SpeciesSerializer
    filterset_class = filters.SpeciesFilter
    lookup_field = "scientific_name"
    lookup_url_kwarg = "species"

    def get_object(self):
        self.kwargs[self.lookup_url_kwarg] = unquote_plus(self.kwargs[self.lookup_url_kwarg])
        return super().get_object()

    @extend_schema(
        summary="Retrieve species information",
        description="Retrieve information for a given species",
        tags=["Species"],
        parameters=[get_path_param("species", filters.SpeciesChoiceFilter)],
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)


@extend_schema(
    summary="List datasets",
    tags=["Dataset"],
    parameters=[
        OpenApiParameter(
            "q",
            str,
            description="Query string to filter results. The string will be searched "
            + "and ranked across dataset's name and description.",
            examples=[OpenApiExample("Example", value="adult")],
        )
    ],
)
class DatasetViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = models.Dataset.objects.all()
    serializer_class = serializers.DatasetSerializer
    filterset_class = filters.DatasetFilter
    lookup_field = "slug"
    lookup_url_kwarg = "dataset"

    def get_object(self):
        return parse_species_dataset(self.kwargs.get("dataset"))

    @extend_schema(
        summary="Retrieve dataset information",
        description="Retrieve information for a given dataset",
        tags=["Dataset"],
        parameters=[get_path_param("dataset", filters.DatasetChoiceFilter)],
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)


@extend_schema(summary="List dataset versions", tags=["Dataset"])
class DatasetVersionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = models.DatasetVersion.objects.all()
    serializer_class = serializers.DatasetVersionSerializer
    filterset_class = filters.DatasetVersionFilter

    def retrieve(self, request, *args, **kwargs):
        # The required `dataset` filter only applies to the list route.
        self.filter_backends = []
        return super().retrieve(request, *args, **kwargs)


@extend_schema(summary="List dataset statistics", tags=["Dataset"])
class StatsViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = models.Dataset.objects.all()
    serializer_class = serializers.StatsSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "dataset"

    def get_object(self):
        return parse_species_dataset(self.kwargs.get("dataset"))

    @extend_schema(
        summary="Retrieve dataset statistics",
        description="Retrieve statistics for a given dataset",
        tags=["Dataset"],
        parameters=[get_path_param("dataset", filters.DatasetChoiceFilter)],
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)


@extend_schema(
    summary="List cell type trees for a dataset",
    description="Return cell type trees for a dataset and their node attributes, including gene markers.",
    tags=["Cell type tree"],
)
class CellTypeTreeViewSet(BaseReadOnlyModelViewSet):
    """List cell type trees and their node attributes for a dataset."""

    queryset = models.CellTypeTree.objects.prefetch_related(
        "nodes__markers__gene",
        "nodes__markers__gene__domains",
        "nodes__markers__gene__genelists",
    )
    serializer_class = serializers.CellTypeTreeSerializer
    filterset_class = filters.CellTypeTreeFilter


@extend_schema(
    summary="List protein domains",
    tags=["Gene"],
    parameters=[
        OpenApiParameter(
            "q",
            str,
            description=filters.DomainFilter().base_filters["q"].label,
            examples=[OpenApiExample("Example", value="kinase")],
        ),
    ],
)
class DomainViewSet(BaseReadOnlyModelViewSet):
    """List protein domains."""

    queryset = models.Domain.objects.all()
    serializer_class = serializers.DomainSerializer
    filterset_class = filters.DomainFilter
    lookup_field = "name"


@extend_schema(summary="List preset lists of genes", tags=["Gene"])
class GeneListViewSet(BaseReadOnlyModelViewSet):
    """List preset lists of genes, such as transcription factors."""

    queryset = models.GeneList.objects.all()
    serializer_class = serializers.GeneListSerializer
    filterset_class = filters.GeneListFilter
    lookup_field = "name"


@extend_schema(
    summary="List modules",
    tags=["Gene module"],
    parameters=[
        OpenApiParameter(
            "q",
            str,
            description=filters.GeneModuleFilter().base_filters["q"].label,
            examples=[OpenApiExample("Example", value="GM5")],
        ),
    ],
)
class GeneModuleViewSet(BaseReadOnlyModelViewSet):
    """List gene modules."""

    queryset = models.GeneModule.objects.all()
    serializer_class = serializers.GeneModuleSerializer
    filterset_class = filters.GeneModuleFilter
    lookup_field = "name"


@extend_schema(summary="List module membership", tags=["Gene module"])
class GeneModuleMembershipViewSet(BaseReadOnlyModelViewSet):
    """List gene membership in gene modules."""

    queryset = models.GeneModuleMembership.objects.prefetch_related("module", "module__dataset", "gene")
    serializer_class = serializers.GeneModuleMembershipSerializer
    filterset_class = filters.GeneModuleMembershipFilter
    lookup_field = "name"


@extend_schema(
    summary="List module similarity",
    tags=["Gene module"],
)
class GeneModuleSimilarityViewSet(BaseReadOnlyModelViewSet):
    """
    List similarity between multiple gene modules across datasets.

    For datasets from different species, comparisons are based on common [orthologs](#/operations/orthologs_list).
    """

    queryset = models.GeneModule.objects.prefetch_related("membership")
    serializer_class = serializers.GeneModuleSimilaritySerializer
    filterset_class = filters.GeneModuleSimilarityFilter
    lookup_field = "name"
    pagination_class = None

    list_genes = False

    def list(self, request, *args, **kwargs):
        # Parse query parameters
        dataset_slug = self.request.query_params.get("dataset")
        dataset2_slug = self.request.query_params.get("dataset2") or dataset_slug  # if undefined, use dataset
        module = self.request.query_params.get("module")
        module2 = self.request.query_params.get("module2")
        sort_modules = self.request.query_params.get("sort_modules") in ["true", "1", "True"]

        dataset = parse_species_dataset(dataset_slug)
        dataset2 = parse_species_dataset(dataset2_slug)

        # Require modules when listing genes (to avoid slowdowns)
        if self.list_genes and not (module and module2):
            raise ValueError("Error: please define 'module' and 'module2' parameters")

        # Check if selected gene modules exist
        for m, d in ((module, dataset), (module2, dataset2)):
            if m is not None and not d.gene_modules.filter(name=m).exists():
                raise ValueError(f"Error: module {m} does not exist in {d}")

        service = services.GeneModuleSimilarityService()
        overlaps = service.compare(dataset, dataset2, module, module2, self.list_genes)

        if self.list_genes:
            # Already serialized
            return Response(overlaps)

        # Sort modules based on highest similarity score
        if sort_modules:
            overlaps = sorted(overlaps, key=lambda x: x["similarity"], reverse=True)

        serializer = self.get_serializer(overlaps, many=True)
        return Response(serializer.data)


@extend_schema(
    summary="List module similarity genes",
    tags=["Gene module"],
)
class GeneModuleSimilarityGenesViewSet(GeneModuleSimilarityViewSet):
    """
    List unique and shared genes between gene modules across datasets.

    For datasets from different species, comparisons are based on common [orthologs](#/operations/orthologs_list).
    """

    serializer_class = serializers.GeneModuleSimilarityGeneSerializer
    filterset_class = filters.GeneModuleSimilarityGenesFilter

    list_genes = True


@extend_schema(summary="List module eigengenes", tags=["Gene module"])
class GeneModuleEigengeneViewSet(BaseReadOnlyModelViewSet):
    """List module eigengene values for each metacell."""

    queryset = models.GeneModuleEigengene.objects.prefetch_related(
        "module", "module__dataset", "metacell", "metacell__type"
    )
    serializer_class = serializers.GeneModuleEigengeneSerializer
    filterset_class = filters.GeneModuleEigengeneFilter
    lookup_field = "name"


@extend_schema(
    summary="List genes",
    tags=["Gene"],
    parameters=[
        OpenApiParameter(
            "genes",
            str,
            description=filters.GeneFilter().base_filters["genes"].label,
            examples=[OpenApiExample("Example", value="Transcription factors,Pkinase,Tadh_P33902")],
        ),
        OpenApiParameter(
            "q",
            str,
            description=filters.GeneFilter().base_filters["q"].label,
            examples=[OpenApiExample("Example", value="ATP binding")],
        ),
    ],
)
class GeneViewSet(BaseReadOnlyModelViewSet):
    """List genes."""

    queryset = fetch_genes_with_relations()
    serializer_class = serializers.GeneSerializer
    filterset_class = filters.GeneFilter
    lookup_field = "name"

    @extend_schema(
        parameters=[
            OpenApiParameter("q", exclude=True),
            OpenApiParameter("genes", exclude=True),
        ],
        request=serializers.GeneRequestSerializer,
        operation_id="genes_post",
        responses={200: serializers.GeneSerializer(many=True)},
    )
    def create(self, request, *args, **kwargs):
        """Inject POST request data into GET parameters and call GET method."""

        genes = request.data.get("genes")
        genes = ",".join(genes) if genes and genes != [""] else [""]

        query_params = request.query_params.copy()
        query_params.update({**request.data, "genes": genes})

        request._request.GET = query_params
        return self.list(request, *args, **kwargs)


@extend_schema(summary="List orthologs", tags=["Gene", "Cross-species"])
class OrthologViewSet(BaseReadOnlyModelViewSet):
    """List gene orthologs."""

    queryset = models.Ortholog.objects.prefetch_related(
        "gene",
        "gene__mge",
        "gene__mge__dataset",
        "gene__mge__metacell",
        "gene__mge__metacell__type",
    )
    serializer_class = serializers.OrthologSerializer
    lookup_field = "orthogroup"
    filterset_class = filters.OrthologFilter


@extend_schema(
    summary="List metacell similarity scores",
    tags=["Cross-species"],
    parameters=[
        OpenApiParameter(
            "dataset",
            str,
            description="The <a href='#/operations/datasets_list'>dataset's slug</a>.",
            required=True,
        ),
        OpenApiParameter(
            "dataset2",
            str,
            description="The <a href='#/operations/datasets_list'>dataset's slug</a> of the second metacell type.",
            required=True,
        ),
    ],
)
class MetacellTypeSimilarityViewSet(BaseReadOnlyModelViewSet):
    """List metacell similarity scores between cell types of different datasets."""

    queryset = models.MetacellTypeSimilarity.objects.prefetch_related(
        "metacelltype",
        "metacelltype__dataset",
        "metacelltype2",
        "metacelltype2__dataset",
    )
    serializer_class = serializers.MetacellTypeSimilaritySerializer
    filterset_class = filters.MetacellTypeSimilarityFilter

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)

        dataset_slug = self.request.query_params.get("dataset")
        dataset2_slug = self.request.query_params.get("dataset2")
        if not dataset_slug or not dataset2_slug:
            return queryset

        ds1 = parse_species_dataset(dataset_slug)
        ds2 = parse_species_dataset(dataset2_slug)

        qs = queryset.annotate(
            order_flag=Case(
                When(metacelltype__dataset=ds1, metacelltype2__dataset=ds2, then=Value(0)),
                When(metacelltype__dataset=ds2, metacelltype2__dataset=ds1, then=Value(1)),
                default=Value(2),  # fallback
                output_field=IntegerField(),
            )
        ).order_by("order_flag")
        return qs


@extend_schema(summary="List ortholog counts", tags=["Gene"])
class OrthologCountViewSet(BaseReadOnlyModelViewSet):
    """List ortholog gene counts per species (ordered by count)."""

    queryset = models.Ortholog.objects.all()
    serializer_class = serializers.OrthologCountSerializer
    filterset_class = filters.OrthologCountFilter

    def get_queryset(self):
        orthogroup = self.request.query_params.get("orthogroup")
        if orthogroup and not self.queryset.filter(orthogroup=orthogroup).exists():
            raise NotFound(detail=f"Orthogroup '{orthogroup}' not found.")

        qs = self.queryset.values("species__scientific_name").annotate(count=Count("id")).order_by("-count")
        return qs


class ExpressionPrefetchMixin:
    """Mixin to prefetch gene expression for metacell views."""

    related_field = "mge"
    expression_related_name = "mge"
    expression_model = models.MetacellGeneExpression

    def get_queryset(self):
        gene = self.request.query_params.get("gene", None)
        dataset = self.request.query_params.get("dataset", None)

        if dataset and gene:
            # Check if gene expression data for the selected gene exists
            filters = {f"{self.related_field}__gene__name": gene}
            if not self.queryset.filter(**filters).exists():
                raise NotFound(f"No gene expression data found for {gene} in {dataset}")

            # Prefetch gene expression
            queryset = self.queryset.prefetch_related(
                Prefetch(
                    self.expression_related_name,
                    queryset=self.expression_model.objects.filter(gene__name=gene),
                    to_attr="gene_expression",
                )
            )
            return queryset
        return self.queryset


@extend_schema(summary="List single cells", tags=["Single cell"])
class SingleCellViewSet(BaseReadOnlyModelViewSet):
    """List single cells for a given dataset."""

    queryset = models.SingleCell.objects.prefetch_related("metacell", "metacell__type")
    serializer_class = serializers.SingleCellSerializer
    filterset_class = filters.SingleCellFilter
    lookup_field = "name"

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({"request": self.request})
        dataset = context["request"].GET.get("dataset")
        gene = context["request"].GET.get("gene")
        if gene is None:
            expression_dictionary = {}
        else:
            expression_data_manager = ExpressionDataManager(dataset, gene)
            expression_dictionary = expression_data_manager.get_expression_dictionary()
        context.update({"expression_dictionary": expression_dictionary})
        return context


@extend_schema(summary="List metacells", tags=["Metacell"])
class MetacellViewSet(ExpressionPrefetchMixin, BaseReadOnlyModelViewSet):
    """List metacells for a given dataset."""

    queryset = models.Metacell.objects.prefetch_related("type")
    serializer_class = serializers.MetacellSerializer
    filterset_class = filters.MetacellFilter
    lookup_field = "name"


@extend_schema(summary="List metacell edges", tags=["Metacell"])
class MetacellEdgeViewSet(BaseReadOnlyModelViewSet):
    """List metacell edges (visualised in projections) for a given dataset."""

    queryset = models.MetacellEdge.objects.prefetch_related("metacell", "metacell2")
    serializer_class = serializers.MetacellEdgeSerializer
    filterset_class = filters.MetacellEdgeFilter


@extend_schema(
    summary="List gene expression per single cell",
    tags=["Single cell", "Gene"],
    request=serializers.SingleCellGeneExpressionSerializer,
    parameters=[
        OpenApiParameter(
            "gene",
            int,
            "query",
            True,
            "gene name",
            examples=[OpenApiExample("Example", value="9999")],
        ),
        OpenApiParameter(
            "dataset",
            int,
            "query",
            True,
            "dataset slug",
            examples=[OpenApiExample("Example", value="spongilla-lacustris-adult")],
        ),
    ],
)
class SingleCellGeneExpressionViewSet(viewsets.GenericViewSet):
    """List single-cell expression data for a gene in a dataset."""

    http_method_names = ["get"]
    serializer_class = serializers.SingleCellGeneExpressionSerializer
    queryset = models.SingleCellGeneExpression.objects.none()
    filterset_class = None
    pagination_class = None

    def list(self, request, *args, **kwargs):
        gene = request.query_params.get("gene")
        dataset = request.query_params.get("dataset")
        expression_data_manager = ExpressionDataManager(dataset, gene)
        try:
            data = expression_data_manager.create_singlecellexpression_models()
            serializer = self.get_serializer(instance=data, many=True)
            return Response(serializer.data)
        except OSError:
            logger.exception("Error reading expression data for %s in %s", gene, dataset)
            return Response("detail: error reading expression data", status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@extend_schema(
    summary="List gene expression per metacell",
    tags=["Metacell", "Gene"],
    parameters=[
        OpenApiParameter(
            "genes",
            str,
            description=filters.MetacellGeneExpressionFilter().base_filters["genes"].label,
            examples=[OpenApiExample("Example", value="Transcription factors,Pkinase,Tadh_P33902")],
        ),
        OpenApiParameter(
            "metacells",
            str,
            description=filters.MetacellGeneExpressionFilter().base_filters["metacells"].label,
            examples=[OpenApiExample("Example", value="12,30,Peptidergic1")],
        ),
    ],
)
class MetacellGeneExpressionViewSet(BaseReadOnlyModelViewSet):
    """List gene expression data per metacell."""

    queryset = models.MetacellGeneExpression.objects.prefetch_related(
        "metacell", "metacell__type", "gene", "gene__domains"
    )
    serializer_class = serializers.MetacellGeneExpressionSerializer
    filterset_class = filters.MetacellGeneExpressionFilter


@extend_schema(
    summary="List correlated genes",
    tags=["Gene"],
    parameters=[
        OpenApiParameter(
            "ordering",
            str,
            description=get_enum_description(
                filters.CorrelatedGenesFilter().base_filters["ordering"].label,
                dict(filters.CorrelatedGenesFilter().base_filters["ordering"].extra["choices"]),
            ),
            enum=dict(filters.CorrelatedGenesFilter().base_filters["ordering"].extra["choices"]),
            examples=[OpenApiExample("Example", value="-pearson")],
        )
    ],
)
class CorrelatedGenesViewSet(BaseReadOnlyModelViewSet):
    """List correlated genes for a given gene and dataset."""

    queryset = models.GeneCorrelation.objects.all()
    serializer_class = serializers.CorrelatedGenesSerializer
    filterset_class = filters.CorrelatedGenesFilter


@extend_schema(
    summary="List cell type markers",
    tags=["Metacell"],
    parameters=[
        OpenApiParameter(
            name="metacells",
            type=str,
            location="query",
            required=True,
            description=filters.MetacellMarkerFilter().base_filters["metacells"].label,
            examples=[OpenApiExample("Example", value="12,30,Peptidergic1")],
        )
    ],
)
class MetacellMarkerViewSet(BaseReadOnlyModelViewSet):
    """List gene markers of selected metacells.

    Runs a single CTE-based query against PostgreSQL instead of the
    django-filter annotation pipeline. The ORM equivalent still lives in
    ``filters.MetacellMarkerFilter.select_metacells`` for reference.
    """

    serializer_class = serializers.MetacellMarkerSerializer
    filterset_class = filters.MetacellMarkerFilter  # kept for OpenAPI parameter docs
    queryset = models.Gene.objects.none()

    _MARKER_SQL = """
        WITH fg_metacells AS (
            SELECT mc.id AS metacell_id
            FROM app_metacell mc
            LEFT JOIN app_metacelltype mct ON mc.type_id = mct.id
            WHERE mc.dataset_id = %(dataset_id)s
              AND (mc.name = ANY(%(names)s) OR mct.name = ANY(%(names)s))
        ),
        -- Foreground membership is evaluated ONCE per row here and reused by every
        -- aggregate below, instead of once per FILTER clause (which the planner turns
        -- into six separate hashed SubPlans, i.e. six probes for every expression
        -- row). Membership is expressed as ``IN (subquery)`` rather than a join to
        -- ``fg_metacells``: PostgreSQL evaluates it as a hashed SubPlan (built once,
        -- probed per row), whereas a join is prone to a nested loop over every
        -- expression row when the foreground set is small, which is catastrophic on
        -- large datasets (millions of rows).
        --
        -- Two planner fences make this work and BOTH are required:
        --   OFFSET 0   stops the subquery being pulled up, which would substitute
        --              ``is_fg`` back into each FILTER and restore the six SubPlans.
        --   ORDER BY   keeps the gene_id-ordered index path, so the GroupAggregate
        --              below still consumes ``app_mge_dataset_gene_covering``
        --              directly; without it the planner sorts every expression row
        --              (external merge, ~400MB on a 10M-row dataset) and the rewrite
        --              loses more than it gains.
        -- ``is_fg`` is never NULL (both metacell_id columns are NOT NULL), so
        -- ``NOT is_fg`` is equivalent to the ``NOT IN`` it replaces.
        tagged AS (
            SELECT
                e.gene_id,
                e.umi_raw,
                e.fold_change,
                e.metacell_id IN (SELECT metacell_id FROM fg_metacells) AS is_fg
            FROM app_metacellgeneexpression e
            WHERE e.dataset_id = %(dataset_id)s
            ORDER BY e.gene_id
            OFFSET 0
        ),
        -- MATERIALIZED is load-bearing: without it PostgreSQL inlines ``stats``
        -- (single reference) and pushes the outer having-column filter down into
        -- this aggregate node as a *fresh copy* of the aggregate expression.
        -- The copy carries its own SubPlan, so it does not compare equal() to the
        -- one in the target list and is not deduplicated -- the selected aggregate
        -- is then computed twice over every expression row (worst on ``median``,
        -- where percentile_cont is the expensive one). Materializing costs nothing:
        -- the result is one row per gene, and the filter runs against that instead.
        stats AS MATERIALIZED (
            SELECT
                t.gene_id,
                sum(t.umi_raw) FILTER (WHERE t.is_fg) AS fg_sum_umi,
                sum(t.umi_raw) FILTER (WHERE NOT t.is_fg) AS bg_sum_umi,
                avg(t.fold_change) FILTER (WHERE t.is_fg) AS fg_mean_fc,
                avg(t.fold_change) FILTER (WHERE NOT t.is_fg) AS bg_mean_fc,
                percentile_cont(0.5) WITHIN GROUP (ORDER BY t.fold_change)
                    FILTER (WHERE t.is_fg) AS fg_median_fc,
                percentile_cont(0.5) WITHIN GROUP (ORDER BY t.fold_change)
                    FILTER (WHERE NOT t.is_fg) AS bg_median_fc
            FROM tagged t
            GROUP BY t.gene_id
        )
        SELECT
            s.gene_id AS id,
            s.bg_sum_umi,
            s.fg_sum_umi,
            CASE WHEN s.fg_sum_umi + s.bg_sum_umi = 0 THEN NULL
                 ELSE s.fg_sum_umi::float / (s.fg_sum_umi + s.bg_sum_umi) * 100
            END AS umi_perc,
            s.fg_mean_fc,
            s.bg_mean_fc,
            s.fg_median_fc,
            s.bg_median_fc
        FROM stats s
        WHERE {having_col} >= %(fc_min)s
        ORDER BY {having_col} DESC NULLS LAST, s.gene_id
    """

    _ANNOTATION_FIELDS = (
        "bg_sum_umi",
        "fg_sum_umi",
        "umi_perc",
        "fg_mean_fc",
        "bg_mean_fc",
        "fg_median_fc",
        "bg_median_fc",
    )

    def filter_queryset(self, queryset):
        # django-filter is bypassed; query parameters are read in get_queryset().
        return queryset

    def get_queryset(self):
        params = self.request.query_params
        dataset_slug = params.get("dataset")
        metacells = params.get("metacells")
        if not dataset_slug or not metacells:
            raise ValidationError({"detail": "Both 'dataset' and 'metacells' are required."})

        fc_min_type = params.get("fc_min_type") or "mean"
        if fc_min_type not in ("mean", "median"):
            raise ValidationError({"fc_min_type": "Must be 'mean' or 'median'."})
        having_col = "s.fg_median_fc" if fc_min_type == "median" else "s.fg_mean_fc"

        try:
            fc_min = float(params.get("fc_min") or 2)
        except (TypeError, ValueError):
            raise ValidationError({"fc_min": "Must be a number."})

        try:
            dataset = parse_species_dataset(dataset_slug)
        except ValueError:
            # Build the client-facing message from the user-supplied slug rather
            # than the exception text, so no internal exception detail leaks out
            # (CodeQL py/stack-trace-exposure).
            raise ValidationError({"dataset": f"Cannot find dataset for {dataset_slug!r}."}) from None
        names = [n.strip() for n in metacells.split(",") if n.strip()]

        sql = self._MARKER_SQL.format(having_col=having_col)
        return models.Gene.objects.raw(
            sql,
            params={"dataset_id": dataset.id, "names": names, "fc_min": fc_min},
        )

    def list(self, request, *args, **kwargs):
        raw_rows = list(self.get_queryset())

        ids = [g.id for g in raw_rows]
        prefetched = {g.id: g for g in models.Gene.objects.filter(id__in=ids).prefetch_related("domains", "genelists")}
        results = []
        for raw in raw_rows:
            gene = prefetched.get(raw.id)
            if gene is None:
                continue
            for attr in self._ANNOTATION_FIELDS:
                setattr(gene, attr, getattr(raw, attr, None))
            results.append(gene)

        page = self.paginate_queryset(results)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        return Response(self.get_serializer(results, many=True).data)

    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)


@extend_schema(summary="List metacell counts", tags=["Metacell"])
class MetacellCountViewSet(BaseReadOnlyModelViewSet):
    queryset = models.MetacellCount.objects.prefetch_related("metacell", "metacell__type")
    serializer_class = serializers.MetacellCountSerializer
    filterset_class = filters.MetacellCountFilter


@extend_schema(summary="Search gene-associated data", tags=["Gene", "Gene module"])
class GeneSearchViewSet(BaseReadOnlyModelViewSet):
    """Search query across gene annotation, preset lists, modules and domains."""

    queryset = models.Gene.objects.none()
    serializer_class = serializers.GeneSearchSerializer
    pagination_class = None

    SEARCHES = {
        "gene_lists": (filters.GeneListFilter, models.GeneList.objects.all(), serializers.GeneListSerializer),
        "gene_modules": (filters.GeneModuleFilter, models.GeneModule.objects.all(), serializers.GeneModuleSerializer),
        "domains": (filters.DomainFilter, models.Domain.objects.all(), serializers.DomainSerializer),
        "genes": (filters.GeneFilter, models.Gene.objects.all(), serializers.GeneSerializer),
    }

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "dataset",
                str,
                required=False,
                description="The [dataset's slug](#/operations/datasets_list). If omitted, searches in all species.",
                examples=[OpenApiExample("Dataset", value="amphimedon-queenslandica-adult")],
            ),
            OpenApiParameter(
                "q",
                str,
                description="Query string to search.",
                examples=[OpenApiExample("Query", value="ATP")],
            ),
            OpenApiParameter(
                "species",
                str,
                required=False,
                description="Filter by species scientific name. Only used when `dataset` is not provided.",
                examples=[OpenApiExample("Species", value="Amphimedon queenslandica")],
            ),
            OpenApiParameter(
                "limit",
                int,
                description="Number of results to return per category (`3` by default).",
            ),
        ],
    )
    def list(self, request):
        q = request.query_params.get("q")
        dataset = request.query_params.get("dataset")
        limit = int(request.query_params.get("limit", 3))
        offset = int(request.query_params.get("offset", 0))
        species = request.query_params.get("species")

        if dataset:
            species = parse_species_dataset(dataset).species.scientific_name
            params = {
                "q": q,
                "species": species,
                "dataset": dataset,
                "order_by_gene_count": True,
            }
            context = {"species": species}
        else:
            params = {
                "q": q,
                "order_by_gene_count": True,
            }
            if species:
                params["species"] = species
            context = {"species": species} if species else {}

        data = {}
        for key, (filterset_cls, queryset, serializer_cls) in self.SEARCHES.items():
            if key == "genes" and q:
                count, genes = self._search_genes(q, species=species, offset=offset, limit=limit)
                data[key] = serializer_cls(genes, many=True, context=context).data
                data[f"{key}_count"] = count
                continue

            qs = filterset_cls(data=params, queryset=queryset).qs
            count = qs.count()
            sliced = qs[offset : offset + limit]
            data[key] = serializer_cls(sliced, many=True, context=context).data
            data[f"{key}_count"] = count

        return Response(data)

    def _search_genes(self, q, species, offset, limit):
        """Search genes by similarity, one indexed scan per source joined by UNION."""

        def matches(field, lookup):
            queryset = models.Gene.objects.all()
            if species:
                queryset = queryset.filter(species__scientific_name=species)
            return (
                queryset.filter(**{f"{lookup}__trigram_strict_word_similar": q})
                .order_by()
                .annotate(similarity=TrigramStrictWordSimilarity(F(field), Value(q)))
                .values("id", "similarity")
            )

        domains = models.Gene.objects.all()
        if species:
            domains = domains.filter(species__scientific_name=species)
        domains = (
            domains.filter(domains__name__trigram_strict_word_similar=q)
            .order_by()
            .annotate(similarity=TrigramStrictWordSimilarity(F("domains__name"), Value(q)))
            .values("id", "similarity")
        )

        combined = matches("name", "name").union(matches("description", "description"), domains)

        best = {}
        for entry in combined:
            gene_id = entry["id"]
            if gene_id not in best or entry["similarity"] > best[gene_id]:
                best[gene_id] = entry["similarity"]

        ranked = sorted(best.items(), key=lambda item: (-item[1], item[0]))
        count = len(ranked)
        ids = [gene_id for gene_id, _ in ranked[offset : offset + limit]]

        index = fetch_genes_with_relations(ids).in_bulk(ids)
        return count, [index[gene_id] for gene_id in ids]


@extend_schema(
    summary="Align sequences",
    description="Align query sequences against the protein sequences in the BCA database "
    + f"using [DIAMOND {settings.DIAMOND_VERSION}](https://github.com/bbuchfink/diamond).",
    tags=["Sequence alignment"],
)
class AlignViewSet(viewsets.ViewSet):
    serializer_class = serializers.AlignRequestSerializer
    limit = settings.MAX_ALIGNMENT_SEQS  # Limit number of sequences to align

    examples = getattr(serializers.AlignRequestSerializer, "_spectacular_annotation", {}).get("examples", [])

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "species",
                str,
                location="query",
                required=True,
                description=serializers.AlignRequestSerializer().fields["species"].help_text,
                examples=[OpenApiExample("Species", value=examples[0].value["species"])],
            ),
            OpenApiParameter(
                "sequences",
                str,
                location="query",
                required=True,
                examples=[OpenApiExample(e.name, value=e.value["sequences"]) for e in examples],
                description=serializers.AlignRequestSerializer().fields["sequences"].help_text,
            ),
            OpenApiParameter(
                "type",
                str,
                location="query",
                required=True,
                enum=serializers.AlignRequestSerializer().fields["type"].choices,
                description=serializers.AlignRequestSerializer().fields["type"].help_text,
            ),
        ],
        operation_id="align_get",
        responses={200: serializers.AlignResponseSerializer(many=True)},
    )
    def list(self, request):
        serializer = self.serializer_class(data=request.query_params)
        return self.process_request(serializer)

    @extend_schema(
        request=serializers.AlignRequestSerializer,
        operation_id="align_post",
        responses={200: serializers.AlignResponseSerializer(many=True)},
    )
    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        return self.process_request(serializer)

    def process_request(self, serializer):
        """
        Generalized function to handle both GET and POST requests.
        """
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = self.align(data["species"], data["sequences"], data["type"])
        return Response(result)

    def align(self, species, sequences, type):
        """
        Align query sequences against proteome database from the species.
        """
        s = models.Species.objects.get(scientific_name=species)
        db = s.files.filter(type="DIAMOND").first()

        if db is None:
            raise ValueError(f"{species} does not have a DIAMOND database.")

        # Avoid literal newlines from GET request
        sequences = sequences.replace("\\n", "\n")

        # Check sequence limit
        num_seq = 0
        for line in sequences.splitlines():
            if line.startswith(">"):
                num_seq += 1
                if num_seq > self.limit:
                    raise ValueError(f"Query can only contain up to {self.limit} FASTA sequences")

        program = "blastp" if type in (None, "aminoacids") else "blastx"

        # Write query sequences to temporary file
        with tempfile.NamedTemporaryFile(delete=False, mode="w", suffix=".fasta") as query_file:
            if not sequences.startswith((">", "@")):
                query_file.write(">query\n")
            query_file.write(sequences)
            query_file.write("\n")
            query_path = query_file.name
        with tempfile.NamedTemporaryFile(suffix=".m8", delete=False) as out_file:
            out_path = out_file.name

        results = []
        try:
            cmd = [
                "diamond",
                program,
                "--query",
                query_path,
                "--db",
                db.file.path,
                "--out",
                out_path,
            ]
            subprocess.run(cmd, check=True, capture_output=True, text=True)  # nosec B603, B404

            columns = list(serializers.AlignResponseSerializer().fields.keys())

            with open(out_path) as file:
                for line in file:
                    values = line.strip().split("\t")
                    entry = dict(zip(columns, values))
                    results.append(entry)
        except subprocess.CalledProcessError as e:
            # Raise error if command fails
            raise subprocess.SubprocessError(e.stderr)
        finally:
            # Clean up temporary files
            for f in [query_path, out_path]:
                if os.path.exists(f):
                    os.remove(f)

        return results


@extend_schema(
    summary="Analyze functional enrichment",
    tags=["Functional enrichment"],
    description=f"""
Perform **functional enrichment analysis** on a set of genes: tests whether
Gene Ontology (GO) terms or Pfam domains are enriched or depleted in the query
relative to the background.

Both tests use a hypergeometric model with Bonferroni correction, via
[GOATOOLS {settings.GOATOOLS_VERSION}](https://github.com/tanghaibao/goatools).
Results are returned as a single list sorted by FDR (q-value). Each row's
`namespace` field identifies the source:

- `BP`: biological process (GO term)
- `CC`: cellular component (GO term)
- `MF`: molecular function (GO term)
- `Pfam`: Pfam protein domain

Background genes are derived from all the genes in the selected dataset's metacell gene expression.

> Processing may take 10+ seconds depending on input.
> Please use responsibly to avoid excessive server load.
""",
)
class EnrichmentAnalysisViewSet(viewsets.ViewSet):
    """Perform enrichment analysis."""

    queryset = models.Gene.objects.all()
    pagination_class = None

    def _prepare_gene_query(self, dataset, genes):
        """Create array of gene names from genes, modules, lists and domains."""

        if len(genes) == 0:
            raise NotFound(detail="Genes not found.")

        queryset = dataset.species.genes.filter(
            Q(name__in=genes)
            | Q(domains__name__in=genes)
            | Q(genelists__name__in=genes)
            | Q(modules__module__name__in=genes, modules__module__dataset=dataset)
        ).distinct()

        # Get name of selected genes
        query = list(queryset.values_list("name", flat=True))
        return query

    @extend_schema(
        request=serializers.EnrichmentAnalysisRequestSerializer,
        operation_id="enrichment_post",
        responses={200: serializers.GOEnrichmentResultSerializer(many=True)},
    )
    def create(self, request, *args, **kwargs):
        input_serializer = serializers.EnrichmentAnalysisRequestSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        validated = input_serializer.validated_data

        # Parse query parameters
        dataset = parse_species_dataset(validated.get("dataset"))
        genes = self._prepare_gene_query(dataset, validated.get("genes"))

        qvalue = validated.get("qvalue", 0.05)
        background = list(dataset.mge.values_list("gene__name", flat=True).distinct())

        obsolete = validated["obsolete"] or False

        # Read OBO and functional annotation
        go_obo_file = models.GlobalFile.objects.filter(type="go-basic-obo").first()
        if go_obo_file is None:
            raise NotFound(detail="No GO OBO file available")
        go_obo = go_obo_file.file.path

        functional_annotation_file = dataset.files.filter(type="functional-annotation").first()
        if functional_annotation_file is None:
            raise NotFound(detail=f"No functional annotation found for {dataset.get_label()}")
        functional_annotation = functional_annotation_file.file.path
        gene2go, gene2pfam = services.read_functional_annotations(functional_annotation)

        go_service = services.GeneOntologyEnrichmentService(
            go_obo,
            gene2go=gene2go,
            background_genes=background,
            qvalue=qvalue,
            methods=["bonferroni"],
            load_obsolete=obsolete,
        )
        go_results = go_service.run(genes, sort=True)

        pfam_service = services.PfamEnrichmentService(gene2pfam=gene2pfam, background_genes=background, qvalue=qvalue)
        pfam_results = pfam_service.run(genes, sort=True)

        go_serializer = serializers.GOEnrichmentResultSerializer(go_results, many=True, context={"obsolete": obsolete})
        pfam_serializer = serializers.EnrichmentResultSerializer(
            pfam_results, many=True, context={"obsolete": obsolete}
        )

        # Merge results and sort by FDR to show the most significant first (as in the UI)
        results = sorted(go_serializer.data + pfam_serializer.data, key=lambda r: r["qvalue"])
        return Response(results)


@extend_schema(summary="List expression conservation scores", tags=["Cross-species", "Gene"])
class ExpressionConservationViewSet(BaseReadOnlyModelViewSet):
    """List expression conservation between orthologous genes across datasets."""

    queryset = (
        models.ExpressionConservation.objects.select_related(
            "orthogroup",
            "gene",
            "gene__species",
            "gene2",
            "gene2__species",
            "dataset",
            "dataset2",
        )
        .prefetch_related(
            "gene__domains",
            "gene2__domains",
        )
        .order_by("-conservation_score")
    )

    serializer_class = serializers.ExpressionConservationSerializer
    filterset_class = filters.ExpressionConservationFilter
