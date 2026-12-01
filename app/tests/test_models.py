from datetime import datetime, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from app.models import (
    Analysis,
    DatasetVersion,
    DBVersion,
    Domain,
    Gene,
    GeneModule,
    Orthogroup,
    Publication,
    Source,
    Species,
    Tool,
)


class TestSpeciesModel(TestCase):
    """Test Species model."""

    @classmethod
    def setUpTestData(cls):
        cls.human = Species.objects.create(
            common_name="human",
            scientific_name="Homo sapiens",
            description="random citizen",
        )
        cls.sponge = Species.objects.create(
            common_name="sponge",
            scientific_name="Amphineuron queenslandicum",
            description="random sponge",
        )
        Gene.objects.create(name="hugene1", species=cls.human)

    def test_slug(self):
        assert self.human.slug == "homo-sapiens"
        assert self.sponge.slug == "amphineuron-queenslandicum"

    def test_get_html(self):
        assert self.human.get_html() == "<i>Homo sapiens</i>"

    def test_get_genes_html_link(self):
        assert "<i>Homo sapiens</i>" in self.human.get_genes_html_link()


class TestDatasetModel(TestCase):
    """Test Dataset model."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.human = Species.objects.create(scientific_name="Homo sapiens")
        cls.sponge = Species.objects.create(scientific_name="Amphineuron queenslandicum")

        cls.baby = cls.human.datasets.create(
            name="baby", image_url="https://upload.wikimedia.org/wikipedia/commons/2/2e/Baby.jpg"
        )
        cls.larva = cls.sponge.datasets.create(name="larva")

    def test_slug(self):
        assert self.baby.slug == "homo-sapiens-baby"
        assert self.larva.slug == "amphineuron-queenslandicum-larva"

    def test_image_source(self):
        assert self.baby.image_source == "Wikimedia"
        assert self.larva.image_source is None

    def test_release_stage(self):
        # Default release is public
        assert self.baby.release == "public"
        assert not self.baby.is_private
        assert not self.baby.is_beta

        # Test non-public release stages
        private = self.human.datasets.create(name="private", release="private")
        beta = self.human.datasets.create(name="beta", release="beta")
        deprecated = self.human.datasets.create(name="old", release="deprecated")

        assert private.is_private
        assert private.is_beta
        assert beta.is_beta
        assert not beta.is_private
        assert not deprecated.is_private
        assert not deprecated.is_beta

    def test_current_version(self):
        assert self.baby.current_version is None

        first = self.baby.versions.create(description="first")
        assert self.baby.current_version == first

        # Make the first version older so ordering is deterministic
        DatasetVersion.objects.filter(pk=first.pk).update(created=timezone.now() - timedelta(days=1))
        second = self.baby.versions.create(description="second")
        assert self.baby.current_version == second

    def test_get_label(self):
        assert self.baby.get_label() == "Homo sapiens (baby)"

        unnamed = self.human.datasets.create()
        assert unnamed.get_label() == "Homo sapiens"

        private = self.human.datasets.create(name="secret", release="private")
        assert private.get_label() == "Homo sapiens (secret) [private]"

        beta = self.human.datasets.create(name="beta", release="beta")
        assert beta.get_label() == "Homo sapiens (beta) [beta]"

    def test_get_label_html(self):
        assert self.baby.get_label(html=True) == "<i>Homo sapiens</i> (baby)"

        beta = self.human.datasets.create(name="beta", release="beta")
        assert (
            beta.get_label(html=True)
            == "<i>Homo sapiens</i> (beta) <span class='badge p-1 fw-normal text-bg-warning'>beta</span>"
        )

    def test_get_release_badge_html(self):
        assert self.baby.get_release_badge_html() == ""
        for release, color in [("beta", "warning"), ("private", "danger"), ("deprecated", "secondary")]:
            dataset = self.human.datasets.create(name=f"{release} dataset", release=release)
            assert (
                dataset.get_release_badge_html()
                == f"<span class='badge p-1 fw-normal text-bg-{color}'>{release}</span>"
            )

    def test_get_html(self):
        assert self.baby.get_html() == "<i>Homo sapiens</i> (baby)"

    def test_string_representation(self):
        assert str(self.baby) == "Homo sapiens (baby)"

    def test_dataset_version_string_representation(self):
        db_version = DBVersion.objects.create(version="v26.11.25", description="test")
        version = self.baby.versions.create(db_version=db_version, description="first")
        assert str(version) == f"{self.baby.slug} - version {version.created:%Y-%m-%d}"

    def test_dataset_version_label(self):
        version = self.baby.versions.create(version="2.2", description="second release")
        assert version.version == "2.2"

    def test_dataset_version_label_defaults_to_none(self):
        version = self.baby.versions.create(description="first")
        assert version.version is None


class TestToolModel(TestCase):
    """Test Tool model."""

    def test_string_representation_with_version(self):
        tool = Tool.objects.create(tool="orthofinder", version="2.5.0")
        assert str(tool) == "orthofinder 2.5.0"

    def test_string_representation_without_version(self):
        tool = Tool.objects.create(tool="bca-utils")
        assert str(tool) == "bca-utils"

    def test_name_version_is_unique(self):
        Tool.objects.create(tool="orthofinder", version="2.5.0")

        # Same name + version is rejected (savepoint keeps the outer transaction usable)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Tool.objects.create(tool="orthofinder", version="2.5.0")

        # Same name, different version is allowed
        assert Tool.objects.create(tool="orthofinder", version="2.6.0")

    def test_pipeline_groups_tools(self):
        pipeline = Tool.objects.create(tool="cross_species_pipeline")
        bonsai = Tool.objects.create(tool="bonsai", version="1.0.0", pipeline=pipeline)
        hmm = Tool.objects.create(tool="hmm", version="3.2.1", pipeline=pipeline)

        assert bonsai.pipeline == pipeline
        assert hmm.pipeline == pipeline
        assert set(pipeline.tools.all()) == {bonsai, hmm}


class TestAnalysisModel(TestCase):
    """Test Analysis model."""

    @classmethod
    def setUpTestData(cls):
        cls.human = Species.objects.create(scientific_name="Homo sapiens")
        cls.dataset = cls.human.datasets.create(name="baby")
        cls.db_version = DBVersion.objects.create(version="v26.11.25", description="test")
        cls.version = cls.dataset.versions.create(db_version=cls.db_version, description="first")

    def test_metadata_defaults_to_empty_dict(self):
        analysis = Analysis.objects.create(category="orthology")
        assert analysis.metadata == {}

    def test_category_display(self):
        analysis = Analysis.objects.create(category="orthology")
        assert analysis.get_category_display() == "Orthology"

    def test_label_without_dataset_versions(self):
        analysis = Analysis.objects.create(category="orthology")
        assert analysis.get_label() == "Orthology"
        assert str(analysis) == "Orthology"

    def test_label_for_unsaved_instance(self):
        # Without a pk, the label falls back to the category display
        assert Analysis(category="phylogeny").get_label() == "Phylogeny"

    def test_label_includes_dataset_versions(self):
        analysis = Analysis.objects.create(category="orthology")
        analysis.dataset_versions.add(self.version)
        expected = f"Orthology: {self.dataset.slug} - version {self.version.created:%Y-%m-%d}"
        assert analysis.get_label() == expected

    def test_reverse_analyses_on_dataset_version(self):
        analysis = Analysis.objects.create(category="orthology", db_version=self.db_version)
        analysis.dataset_versions.add(self.version)
        analysis.tools.add(Tool.objects.create(tool="orthofinder", version="2.5.0"))

        assert analysis in self.version.analyses.all()
        assert analysis.db_version == self.db_version
        assert analysis.tools.count() == 1


class TestHtmlLinkMixin(TestCase):
    """Test HtmlLinkMixin HTML helpers for Species and Dataset."""

    @classmethod
    def setUpTestData(cls):
        cls.mouse = Species.objects.create(
            scientific_name="Mus musculus",
            common_name="mouse",
            image_url="https://example.com/mouse.png",
        )
        cls.adult = cls.mouse.datasets.create(name="adult")

    def test_get_image_html(self):
        assert "img" in self.mouse.get_image_html()
        assert "img" in self.adult.get_image_html()

    def test_get_html_label_with_image(self):
        label = self.mouse.get_html_label_with_image()
        assert "<i>Mus musculus</i>" in label
        assert "text-secondary" not in label

        label = self.mouse.get_html_label_with_image(show_common_name=True)
        assert "<span class='text-secondary small'>mouse</span>" in label

    def test_get_html_link(self):
        link = self.adult.get_html_link()
        assert f'href="{self.adult.get_absolute_url()}"' in link
        assert "d-flex align-items-center gap-1" in link
        assert "<i>Mus musculus</i>" in link

        link = self.adult.get_inline_html_link()
        assert "d-flex" not in link

        link = self.adult.get_named_html_link()
        assert "<span class='text-secondary small'>mouse</span>" in link


class TestPublicationModel(TestCase):
    """Test Publication model."""

    @classmethod
    def setUpTestData(cls):
        # Create DOI source to test external source links
        Source.objects.create(
            name="DOI", description="DOI Foundation", url="https://doi.org", query_url="https://doi.org/{{id}}"
        )

        cls.dna = Publication.objects.create(
            title="Molecular structure of nucleic acids; a structure for deoxyribose nucleic acid",
            authors="James D Watson, Francis H Crick",
            year=1953,
            journal="Nature",
            pmid=13054692,
            doi="10.1038/171737a0",
        )

        cls.proteins = Publication.objects.create(
            title="The origin and evolution of protein superfamilies",
            authors="Margaret O Dayhoff",
            year=1976,
            journal="Fed Proc",
            pmid=181273,
        )

        cls.genetic_code = Publication.objects.create(
            title="The nucleotide sequence of bacteriophage phiX174",
            authors="Sanger, Coulson, Friedmann, Air, Barrell, Brown, Fiddes, Hutchison, Slocombe, Smith",
            year="1978",
            journal="J Mol Bio",
            pmid=731693,
            doi="10.1016/0022-2836(78)90346-7",
        )

        cls.mouse = Publication.objects.create(
            title="Single-cell transcriptomics of 20 mouse organs creates a Tabula Muris",
            authors="The Tabula Muris Consortium",
            year=2018,
            journal="Nature",
            pmid=30283141,
            doi="10.1038/s41586-018-0590-4",
        )

        cls.standards = Publication.objects.create(
            title="2021 Infusion Therapy Standards of Practice Updates",
            year=2021,
            journal="J Infus Nurs",
            pmid=34197345,
            doi="10.1097/NAN.0000000000000436",
        )

    def test_short_citation(self):
        assert self.dna.create_short_citation() == "Watson & Crick, 1953"
        assert self.proteins.create_short_citation() == "Dayhoff, 1976"
        assert self.genetic_code.create_short_citation() == "Sanger et al., 1978"
        assert self.mouse.create_short_citation() == "The Tabula Muris Consortium, 2018"
        assert self.standards.create_short_citation() == "Unknown, 2021"

    def test_string_representation(self):
        assert str(self.dna) == self.dna.create_short_citation()
        assert str(self.proteins) == self.proteins.create_short_citation()
        assert str(self.mouse) == self.mouse.create_short_citation()

    def test_get_source_html_link(self):
        assert (
            self.dna.get_source_html_link().strip()
            == """
            <a href="https://doi.org/10.1038/171737a0" target="_blank">
                Watson & Crick, 1953
            </a>
            """.strip()
        )

        # If no DOI, return just the short citation information without a link
        assert self.proteins.get_source_html_link() == "Dayhoff, 1976"


class TestGeneModuleMembership(TestCase):
    """Test GeneModuleMembership model."""

    @classmethod
    def setUpTestData(cls):
        human = Species.objects.create(scientific_name="Homo sapiens")
        adult = human.datasets.create(name="adult")

        module = GeneModule.objects.create(dataset=adult, name="black")
        gene = human.genes.create(name="BRCA1")
        cls.membership = gene.modules.create(module=module, membership_score=0.341)

    def test_string_representation(self):
        assert str(self.membership) == "black - BRCA1 - 0.341"


class TestGeneModuleEigengene(TestCase):
    """Test GeneModuleEigengene model."""

    @classmethod
    def setUpTestData(cls):
        human = Species.objects.create(scientific_name="Homo sapiens")
        adult = human.datasets.create(name="adult")

        module = GeneModule.objects.create(dataset=adult, name="black")
        metacell = adult.metacells.create(name="1", x=0.34, y=0.23)
        cls.eigengene_value = module.eigengene_values.create(metacell=metacell, eigengene_value=0.167)

    def test_string_representation(self):
        assert str(self.eigengene_value) == "black - 1 - 0.167"


class TestOrtholog(TestCase):
    """Test Ortholog and Orthogroup models."""

    @classmethod
    def setUpTestData(cls):
        cls.human = Species.objects.create(scientific_name="Homo sapiens")
        mouse = Species.objects.create(scientific_name="Mus musculus")
        rat = Species.objects.create(scientific_name="Rattus norvegicus")
        zebrafish = Species.objects.create(scientific_name="Danio rerio")

        cls.human_brca1 = cls.human.genes.create(name="BRCA1")
        mouse_brca1 = mouse.genes.create(name="Brca1")
        rat_brca1 = rat.genes.create(name="Brca1")
        zebrafish_brca1 = zebrafish.genes.create(name="brca1")

        cls.orthogroup = Orthogroup.objects.create(name="OG1")
        cls.orthogroup.orthologs.create(species=cls.human, gene=cls.human_brca1)
        cls.orthogroup.orthologs.create(species=mouse, gene=mouse_brca1)
        cls.orthogroup.orthologs.create(species=rat, gene=rat_brca1)
        cls.orthogroup.orthologs.create(species=zebrafish, gene=zebrafish_brca1)

    def test_string_representation(self):
        assert str(self.orthogroup) == "OG1 (4 orthologs)"
        for o in self.orthogroup.orthologs.all():
            assert str(o) == f"OG1:{o.gene.name} ({o.species.scientific_name})"

    def test_orthogroup_duplicates(self):
        with pytest.raises(IntegrityError):
            Orthogroup.objects.create(name="OG1")

    def test_ortholog_duplicates(self):
        with pytest.raises(IntegrityError):
            self.orthogroup.orthologs.create(species=self.human, gene=self.human_brca1)


class TestDBVersionModel(TestCase):
    """Test DBVersion model."""

    @classmethod
    def setUpTestData(cls):
        cls.first = DBVersion.objects.create(
            version="v26.2.20", description="First version", commit="cc4a78b24e0edfeb3f80fb5f91b9d4b06cda23ab"
        )
        cls.no_commit = DBVersion.objects.create(version="v26.3.21-demo", description="DB changes")
        cls.no_version = DBVersion.objects.create(
            description="Added new species", commit="43cb01defdb95ca0e76dcfbe13ee4658950abddc"
        )
        cls.shorter_commit = DBVersion.objects.create(description="Changed gene modules", commit="43cb")

    def test_model(self):
        assert self.first.version == "v26.2.20"
        assert self.first.commit == "cc4a78b24e0edfeb3f80fb5f91b9d4b06cda23ab"
        assert self.first.description == "First version"
        assert isinstance(self.first.populated_at, datetime)

        assert self.no_commit.version == "v26.3.21-demo"
        assert self.no_commit.commit is None
        assert self.no_commit.description == "DB changes"
        assert isinstance(self.no_commit.populated_at, datetime)

        assert self.no_version.version is None
        assert self.no_version.commit == "43cb01defdb95ca0e76dcfbe13ee4658950abddc"
        assert self.no_version.description == "Added new species"
        assert isinstance(self.no_version.populated_at, datetime)

        assert self.shorter_commit.version is None
        assert self.shorter_commit.commit == "43cb"
        assert self.shorter_commit.description == "Changed gene modules"
        assert isinstance(self.shorter_commit.populated_at, datetime)

    def test_get_short_commit_length(self):
        assert self.first.get_short_commit() == "cc4a78b"
        assert self.first.get_short_commit(length=10) == "cc4a78b24e"
        assert self.no_commit.get_short_commit() is None
        assert self.shorter_commit.get_short_commit() == "43cb"

    def test_string_representaion(self):
        assert str(self.first) == "v26.2.20 (cc4a78b)"
        assert str(self.no_commit) == "v26.3.21-demo"
        assert str(self.no_version) == "43cb01d"

    def test_invalid_dbversion(self):
        """Using NULL for both version and commit should violate database constraint."""
        with pytest.raises(IntegrityError):
            DBVersion.objects.create(description="Invalid")


class TestDomain(TestCase):
    """Test Domain model."""

    @classmethod
    def setUpTestData(cls):
        cls.human = Species.objects.create(scientific_name="Homo sapiens")
        cls.domain = Domain.objects.create(name="domain1", description="domain1")

    def test_get_html_link(self):
        assert self.domain.get_html_link() == '<a href="/entry/domain/domain1/">domain1</a>'
