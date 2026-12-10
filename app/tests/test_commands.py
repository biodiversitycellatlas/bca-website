import hashlib
import json
import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from app.models import Dataset, DatasetQualityControl, GlobalFile, QualityControl, Species, SpeciesFile
from app.tests.test_utils import assert_conforms
from app.tests.views.utils import DataTestCase


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class CreateTestDBTest(TestCase):
    def test_command_output(self):
        out = StringIO()
        call_command("createtestdb", stdout=out)
        self.assertIn("Successfully created Test Database", out.getvalue())


class DumpBioschemasCommandTest(DataTestCase):
    def test_dump_command_reports_every_page(self):
        """`dump_bioschemas` is the paste-into-a-validator helper (see the report, §8.3)."""
        out = StringIO()
        call_command("dump_bioschemas", stdout=out)
        output = out.getvalue()

        assert "NO JSON-LD" not in output
        assert "pages served JSON-LD." in output
        for profile in ("Taxon/1.0-RELEASE", "Gene/1.0-RELEASE", "Dataset/1.0-RELEASE"):
            assert profile in output, f"no page reported {profile}"

    def test_dump_command_raw_mode_emits_only_json(self):
        out = StringIO()
        call_command("dump_bioschemas", f"/atlas/{self.adult_mouse.slug}/", "--raw", stdout=out)
        payload = json.loads(out.getvalue())
        assert_conforms(payload, "Dataset")

    def test_dump_command_raw_mode_wraps_multiple_payloads_in_an_array(self):
        """Several URLs (or a page with several blocks) must still parse as one JSON document."""
        out = StringIO()
        call_command(
            "dump_bioschemas",
            f"/atlas/{self.adult_mouse.slug}/",
            "/entry/species/",
            "--raw",
            stdout=out,
        )
        payloads = json.loads(out.getvalue())
        assert isinstance(payloads, list)
        assert {each["@type"] for each in payloads} == {"Dataset", "CollectionPage"}

    def dumped_url(self, env, *args):
        """Return the `url` of the payload dumped for a gene page under `env`."""
        url = f"/entry/gene/{self.mouse.slug}/{self.brca1.name}/"
        out = StringIO()
        with mock.patch.dict(os.environ, env, clear=True):
            call_command("dump_bioschemas", url, "--raw", *args, stdout=out)
        return json.loads(out.getvalue())["url"], url

    def test_dump_command_builds_urls_from_django_hostname(self):
        """`DJANGO_HOSTNAME` is set in every environment, so it is the natural default."""
        built, url = self.dumped_url({"DJANGO_HOSTNAME": "portal.example.org"})
        assert built == f"http://portal.example.org{url}"

    def test_dump_command_adds_web_port_outside_production(self):
        """`DJANGO_HOSTNAME` is a bare hostname, but dev nginx publishes on WEB_PORT."""
        built, url = self.dumped_url({"DJANGO_HOSTNAME": "portal-bca-gambusia", "WEB_PORT": "8081"})
        assert built == f"http://portal-bca-gambusia:8081{url}"

    def test_dump_command_omits_web_port_in_production(self):
        """Production nginx serves DJANGO_HOSTNAME on 443, so no port belongs in the URL."""
        env = {"DJANGO_HOSTNAME": "portal.example.org", "WEB_PORT": "8081", "ENVIRONMENT": "prod"}
        built, url = self.dumped_url(env)
        assert built == f"https://portal.example.org{url}"

    def test_dump_command_host_option_overrides_the_environment(self):
        env = {"DJANGO_HOSTNAME": "portal.example.org", "WEB_PORT": "8081"}
        built, url = self.dumped_url(env, "--host", "portal-bca-gambusia:8000")
        assert built == f"http://portal-bca-gambusia:8000{url}"

    def test_dump_command_scheme_option_overrides_the_environment(self):
        built, url = self.dumped_url({"DJANGO_HOSTNAME": "portal.example.org"}, "--scheme", "https")
        assert built == f"https://portal.example.org{url}"

    def test_dump_command_requires_a_host_without_django_hostname(self):
        """Guessing a hostname would emit URLs claiming an identity the dump does not have."""
        with pytest.raises(CommandError, match="DJANGO_HOSTNAME is not set"):
            self.dumped_url({})

    def test_dump_command_fails_when_a_page_serves_nothing(self):
        """Non-zero exit makes it usable as a CI check that markup has not vanished."""
        with pytest.raises(CommandError, match="No JSON-LD served by"):
            call_command("dump_bioschemas", "/about/", stdout=StringIO())


class MetadataCommandTest(TestCase):
    def test_without_errors(self):
        out = StringIO()
        call_command("check_metadata", stdout=out)
        self.assertIn("Successfully checked metadata", out.getvalue())

    def test_with_errors(self):
        human = Species.objects.create(
            common_name="metahuman",
            scientific_name="Meta Homo",
            description="random human",
        )
        dataset = Dataset.objects.create(name="Meta Homo - adult", description="random human", species=human)
        quality_control = QualityControl.objects.create(
            type="Mapping", name="Number of eyes", description="number of eyes"
        )
        DatasetQualityControl.objects.create(
            dataset=dataset,
            metric=quality_control,
            value="2",
        )
        out = StringIO()
        call_command("check_metadata", stdout=out)
        self.assertIn("Problems with metadata", out.getvalue())


class DataCommandTest(TestCase):
    def test_without_errors(self):
        out = StringIO()
        call_command("check_data", stdout=out)
        self.assertIn("Successfully checked data", out.getvalue())

    def test_with_errors(self):
        human = Species.objects.create(
            common_name="datahuman",
            scientific_name="data Homo",
            description="human data test",
        )
        Dataset.objects.create(name="Data Homo - adult", description="random human", species=human)
        out = StringIO()
        call_command("check_data", stdout=out)
        self.assertGreater(out.getvalue().count("\n"), 16)


class AddFilesCommandTest(DataTestCase):
    def _write_manifest(self, text):
        manifest = Path(tempfile.mkdtemp()) / "manifest.tsv"
        manifest.write_text(text)
        return manifest

    def test_add_files_creates_rows_with_checksums(self):
        media_root = Path(settings.MEDIA_ROOT)
        (media_root / "musmus").mkdir(parents=True, exist_ok=True)
        genome = b">chr1\nACGT\n"
        (media_root / "musmus" / "demo_genome.fa").write_bytes(genome)

        manifest = self._write_manifest("species\tMus musculus\tGenome\tmusmus/demo_genome.fa\n")
        call_command("add_files", str(manifest), stdout=StringIO())

        file = SpeciesFile.objects.get(species=self.mouse, type="Genome")
        assert file.checksum == hashlib.sha256(genome).hexdigest()

    def test_add_files_is_idempotent(self):
        media_root = Path(settings.MEDIA_ROOT)
        (media_root / "musmus").mkdir(parents=True, exist_ok=True)
        (media_root / "musmus" / "demo_genome.fa").write_bytes(b">chr1\nACGT\n")
        manifest = self._write_manifest("species\tMus musculus\tGenome\tmusmus/demo_genome.fa\n")

        call_command("add_files", str(manifest), stdout=StringIO())
        call_command("add_files", str(manifest), stdout=StringIO())
        assert SpeciesFile.objects.filter(species=self.mouse, type="Genome").count() == 1

    def test_add_files_fails_on_missing_file(self):
        manifest = self._write_manifest("species\tMus musculus\tGenome\tno/such/file.fa\n")
        with pytest.raises(CommandError):
            call_command("add_files", str(manifest), stdout=StringIO())

    def test_add_files_dry_run_creates_nothing(self):
        media_root = Path(settings.MEDIA_ROOT)
        (media_root / "global").mkdir(parents=True, exist_ok=True)
        (media_root / "global" / "orthology.tsv").write_bytes(b"OG_1\tBrca1\n")
        manifest = self._write_manifest("global\t-\torthology\tglobal/orthology.tsv\n")

        call_command("add_files", str(manifest), "--dry-run", stdout=StringIO())
        assert GlobalFile.objects.count() == 0
