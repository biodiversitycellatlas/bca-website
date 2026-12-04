import gzip
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from goatools.obo_parser import GODag
from rest_framework import status
from rest_framework.test import APITestCase

from app.models import (
    GeneList,
    GlobalFile,
    Species,
)
from rest.services import GeneOntologyEnrichmentService, PfamEnrichmentService
from scripts.tests.build_go_obo import GeneOntologyOboBuilder


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class EnrichmentAnalysisTests(APITestCase):
    """Tests enrichment endpoint."""

    go_terms = {
        "GO:0004830",
        "GO:0006412",
        "GO:0006436",
        "GO:0006518",
        "GO:0010835",
        "GO:0016874",
        "GO:0016875",
        "GO:0031334",
        "GO:0043038",
        "GO:0043039",
        "GO:0043043",
        "GO:0043603",
        "GO:0043604",
        "GO:0048813",
        "GO:0140101",
    }

    pfam_domains = {"WHEP-TRS", "tRNA-synt_1b", "RPS7"}

    @classmethod
    def setUpTestData(cls):
        aque = Species.objects.create(scientific_name="Amphimedon queenslandica")
        cls.aque_adult = aque.datasets.create(name="adult")

        # Get OBO file with GO term definitions
        obo_builder = GeneOntologyOboBuilder(base_dir=settings.MEDIA_ROOT)
        go_obo_compressed = obo_builder.output_file.with_suffix(obo_builder.output_file.suffix + ".gz")
        if not go_obo_compressed.exists():
            obo_builder.prepare_filtered_go_obo()
        with gzip.open(go_obo_compressed, "rb") as f:
            go_obo_file = f.read()
        cls.go_obo = GlobalFile.objects.create(
            type="go-basic-obo", file=SimpleUploadedFile("go-basic.obo", go_obo_file)
        )

        # Get functional annotation
        functional_annotation_file = Path(__file__).parent / "test_fixtures" / "functional_annotation.tsv.gz"
        cls.functional_annotation = cls.aque_adult.files.create(
            type="functional-annotation",
            file=SimpleUploadedFile("functional_annotation.tsv.gz", functional_annotation_file.read_bytes()),
        )

        # Prepare background genes: add genes to metacell gene expression based on functional annotation
        mc1 = cls.aque_adult.metacells.create(name="mc1", x="1", y="5")
        cls.genes = []
        with gzip.open(functional_annotation_file, "rt") as f:
            next(f, None)  # skip header
            for line in f:
                if not line.strip():
                    continue
                gene = line.split("\t")[0]
                g = aque.genes.create(name=gene)
                cls.aque_adult.mge.create(gene=g, metacell=mc1)
                cls.genes.append(gene)

    def check_go_results(self, response, dataset, genes, obsolete=False):
        """Validate GO enrichment results."""
        go_results = [d for d in response.data if d["namespace"] != "Pfam"]
        self.assertNotEqual(go_results, [], "Expect non-empty GO results")

        background = dataset.mge.count()
        for d in go_results:
            self.assertRegex(d["term"], r"^GO:\d{7}$", "Expected GO term name")
            self.assertIsInstance(d["fold_enrichment"], (int, float), "Enrichment results")

            if obsolete:
                self.assertGreaterEqual(d["depth"], 0, "GO term depth ≥ 0")

                # Check if returning any obsolete GO term
                self.assertTrue(
                    any(d.get("is_obsolete") for d in go_results),
                    "Expected at least one obsolete term in response",
                )

                # Check if the obsolete status matches the OBO definition
                go_obo = GODag(self.go_obo.file.path, load_obsolete=True, prt=None)
                for d in go_results:
                    self.assertEqual(go_obo[d["term"]].is_obsolete, d.get("is_obsolete"))
            else:
                self.assertGreaterEqual(d["depth"], 0, "GO term depth ≥ 0")
                self.assertNotIn("is_obsolete", d, "No obsolete field")

            self.assertTrue(set(d["genes"]).issubset(set(genes)), "Genes match input in these examples")
            self.assertLessEqual(d["query_count"], len(genes), "Match number of genes")
            self.assertLessEqual(d["query_hit_count"], len(genes), "Match number of genes")
            self.assertLessEqual(d["background_hit_count"], background, "Match number of genes")
            self.assertEqual(d["background_count"], background, "Match all genes")

            self.assertTrue(0 <= d["pvalue"] <= 1, "Expected p-value")
            self.assertTrue(0 <= d["qvalue"] <= 1, "Expected adjusted p-value")
            self.assertLess(d["pvalue"], 0.05, "Significant p-value")
            self.assertLess(d["qvalue"], 0.05, "Significant q-value")
            self.assertLessEqual(d["pvalue"], d["qvalue"], "p-value ≤ adjusted p-value")

            self.assertIn(d["namespace"], {"BP", "CC", "MF"}, "Match specific namespaces")
            self.assertTrue(
                all(isinstance(x, float) for x in d["similarity_coords"]),
                "similarity_coords is a tuple of two numbers",
            )

    def check_pfam_results(self, response, dataset, genes):
        """Validate Pfam domain enrichment results."""
        background = dataset.mge.count()
        pfam_results = [d for d in response.data if d["namespace"] == "Pfam"]
        for d in pfam_results:
            self.assertRegex(d["term"], r"^\w[\w-]+$", "Expected Pfam domain name")
            self.assertEqual(d["namespace"], "Pfam", "Match Pfam namespace")
            self.assertIsNone(d.get("depth"), "No depth for Pfam domains")
            self.assertIsInstance(d["fold_enrichment"], (int, float), "Enrichment results")

            self.assertTrue(set(d["genes"]).issubset(set(genes)), "Genes match input in these examples")
            self.assertLessEqual(d["query_count"], len(genes), "Match number of genes")
            self.assertLessEqual(d["query_hit_count"], len(genes), "Match number of genes")
            self.assertLessEqual(d["background_hit_count"], background, "Match number of genes")
            self.assertEqual(d["background_count"], background, "Match all genes")

            self.assertTrue(0 <= d["pvalue"] <= 1, "Expected p-value")
            self.assertTrue(0 <= d["qvalue"] <= 1, "Expected adjusted p-value")
            self.assertLess(d["pvalue"], 0.05, "Significant p-value")
            self.assertLess(d["qvalue"], 0.05, "Significant q-value")
            self.assertLessEqual(d["pvalue"], d["qvalue"], "p-value ≤ adjusted p-value")

    def check_enrichment_response(self, response, dataset, genes, obsolete=False):
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(any(d["namespace"] != "Pfam" for d in response.data), "Expect GO results")
        self.assertTrue(any(d["namespace"] == "Pfam" for d in response.data), "Expect Pfam results")

        self.check_go_results(response, dataset, genes, obsolete)
        self.check_pfam_results(response, dataset, genes)
        self.assertSetEqual(
            {d["term"] for d in response.data if d["namespace"] == "Pfam"} - self.pfam_domains,
            set(),
            "Expected Pfam domains",
        )

    def test_post(self):
        url = "/api/v1/enrichment/"
        dataset = self.aque_adult
        genes = {"Aque_Aqu2.1.30266_001", "Aque_Aqu2.1.30264_001", "Aque_Aqu2.1.30269_001"}
        data = {"dataset": dataset.slug, "genes": genes}
        response = self.client.post(url, data, format="json")
        self.check_enrichment_response(response, dataset, genes)
        self.assertSetEqual(
            {d["term"] for d in response.data if d["namespace"] != "Pfam"} - self.go_terms,
            set(),
            "Expected GO terms",
        )

        # Test with valid and invalid genes: silently ignores invalid genes
        invalid_genes = {"random", "arbitrary", "gene"}
        valid_genes = {"Aque_Aqu2.1.30266_001", "Aque_Aqu2.1.30264_001", "Aque_Aqu2.1.30269_001"}
        genes = invalid_genes | valid_genes

        data = {"dataset": dataset.slug, "genes": genes}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.check_enrichment_response(response, dataset, valid_genes)

    def test_post_obsolete(self):
        """Test if obsolete terms are included."""
        url = "/api/v1/enrichment/"
        dataset = self.aque_adult
        genes = {"Aque_Aqu2.1.30266_001", "Aque_Aqu2.1.30264_001", "Aque_Aqu2.1.30269_001"}
        data = {"dataset": dataset.slug, "genes": genes, "obsolete": True}
        response = self.client.post(url, data, format="json")
        self.check_enrichment_response(response, dataset, genes, obsolete=True)
        self.assertSetEqual(
            {d["term"] for d in response.data if d["namespace"] != "Pfam"} - self.go_terms,
            set(),
            "Expected GO terms",
        )

    def test_post_no_enrichment(self):
        """Test no enrichment results."""

        url = "/api/v1/enrichment/"
        dataset = self.aque_adult
        genes = {"Aque_Aqu2.1.30266_001", "Aque_Aqu2.1.30264_001"}
        data = {"dataset": dataset.slug, "genes": genes}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_post_gene_queries(self):
        """Test multiple types of gene queries."""

        url = "/api/v1/enrichment/"
        dataset = self.aque_adult
        all_genes = [
            "Aque_Aqu2.1.04552_001",
            "Aque_Aqu2.1.05595_001",
            "Aque_Aqu2.1.06672_001",
            "Aque_Aqu2.1.06863_001",
            "Aque_Aqu2.1.07919_001",
            "Aque_Aqu2.1.13978_001",
            "Aque_Aqu2.1.26492_001",
            "Aque_Aqu2.1.30238_001",
            "Aque_Aqu2.1.30239_001",
            "Aque_Aqu2.1.30240_001",
            "Aque_Aqu2.1.30264_001",
            "Aque_Aqu2.1.30266_001",
            "Aque_Aqu2.1.30269_001",
        ]
        genes = all_genes[0:3]
        genelist_genes = all_genes[3:8]
        module_genes = all_genes[8:13]

        genelist_name = "random list"
        genelist = GeneList.objects.create(name=genelist_name)
        for gene in dataset.species.genes.filter(name__in=genelist_genes):
            genelist.genes.add(gene)

        module_name = "GM23"
        module = self.aque_adult.gene_modules.create(name=module_name)
        for gene in dataset.species.genes.filter(name__in=module_genes):
            module.genes.add(gene)

        # Fetch by all options
        data = {"dataset": dataset.slug, "genes": [*genes, genelist_name, module_name]}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.check_enrichment_response(response, dataset, set(all_genes))

        # Fetch by gene module name alone
        data = {"dataset": dataset.slug, "genes": [module_name]}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.check_enrichment_response(response, dataset, set(all_genes))

        # Fetch by gene list name
        data = {"dataset": dataset.slug, "genes": [genelist_name]}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.check_enrichment_response(response, dataset, set(all_genes))

    def test_post_invalid(self):
        """Test invalid input."""
        url = "/api/v1/enrichment/"

        # No dataset in request
        data = {"genes": []}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("This field is required.", response.data["dataset"])

        # Wrong dataset name
        genes = {"Aque_Aqu2.1.30266_001", "Aque_Aqu2.1.30264_001", "Aque_Aqu2.1.30269_001"}
        data = {"dataset": "random-dataset", "genes": genes}

        with self.assertRaises(ValueError) as ctx:
            response = self.client.post(url, data, format="json")

        self.assertIn("Cannot find dataset for random-dataset", str(ctx.exception))

        # No genes in request
        dataset = self.aque_adult
        data = {"dataset": dataset.slug}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Empty gene array
        data = {"dataset": dataset.slug, "genes": []}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn("Genes not found", response.data["detail"])

        # Non-existing genes
        genes = ["random", "arbitrary", "gene"]
        data = {"dataset": dataset.slug, "genes": genes}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [], "Expect empty results")

    def test_post_no_functional_annotation(self):
        """Dataset without a functional annotation file returns a 404."""
        species = Species.objects.create(scientific_name="Danio rerio")
        dataset = species.datasets.create(name="adult")
        species.genes.create(name="nano-1")

        url = "/api/v1/enrichment/"
        data = {"dataset": dataset.slug, "genes": ["nano-1"]}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["detail"], "No functional annotation found for Danio rerio (adult)")

    def test_post_no_go_obo(self):
        """Missing GO OBO file returns a 404."""
        self.go_obo.delete()

        url = "/api/v1/enrichment/"
        data = {"dataset": self.aque_adult.slug, "genes": ["Aque_Aqu2.1.30266_001"]}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["detail"], "No GO OBO file available")

    def test_service_default_arguments(self):
        """Services default to bonferroni and the full gene set as background."""
        gene2go = {
            "gene_a": {"GO:0004830"},
            "gene_b": {"GO:0004830"},
            "gene_c": {"GO:0006412"},
        }
        go_service = GeneOntologyEnrichmentService(obo_path=self.go_obo.file.path, gene2go=gene2go)
        self.assertEqual([m.method for m in go_service.gostudy.methods], ["bonferroni"])
        self.assertEqual(go_service.gostudy.pop_n, len(gene2go))

        gene2pfam = {"gene_a": {"WHEP-TRS"}, "gene_b": {"RPS7"}}
        pfam_service = PfamEnrichmentService(gene2pfam=gene2pfam)
        self.assertEqual(pfam_service.gostudy.pop_n, len(gene2pfam))
