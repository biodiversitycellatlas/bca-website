from rest_framework import status
from rest_framework.test import APITestCase

from app.models import Gene, Species
from rest.renderers import CSVRenderer, TSVRenderer


class CSVRendererTests(APITestCase):
    """Test CSV rendering of API responses."""

    @classmethod
    def setUpTestData(cls):
        mouse = Species.objects.create(scientific_name="Mus musculus")
        mouse.genes.create(name="Gene1", description="a, comma")
        mouse.genes.create(name="Gene2")

    def test_get_list(self):
        response = self.client.get("/api/v1/genes/?format=csv")
        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"].startswith("text/csv")
        lines = response.content.decode().splitlines()
        assert lines[0] == "# Count: 2"
        assert lines[3] == "species,species_image_url,gene,description,domains,genelists,orthogroups"
        assert lines[4].endswith('Gene1,"a, comma",[],[],[]')
        assert lines[5].endswith("Gene2,,[],[],[]")

    def test_get_empty_list(self):
        Gene.objects.all().delete()
        response = self.client.get("/api/v1/genes/?format=csv")
        assert response.status_code == status.HTTP_200_OK
        assert response.content == b"# Count: 0\n# Next: None\n# Previous: None\n"

    def test_get_paginated(self):
        response = self.client.get("/api/v1/genes/?limit=1&format=csv")
        assert response.status_code == status.HTTP_200_OK
        lines = response.content.decode().splitlines()
        assert lines[0] == "# Count: 2"
        assert lines[1].startswith("# Next: ")
        assert lines[2] == "# Previous: None"

    def test_header_is_union_of_row_keys(self):
        """Rows with different shapes stay aligned; missing values render as empty."""
        renderer = CSVRenderer()
        data = [{"a": 1, "b": 2}, {"b": 3, "c": 4}]
        assert renderer.render(data) == "a,b,c\r\n1,2,\r\n,3,4\r\n"

    def test_header_keeps_first_seen_order(self):
        renderer = CSVRenderer()
        data = [{"b": 2, "a": 1}, {"a": 3}]
        assert renderer.render(data) == "b,a\r\n2,1\r\n,3\r\n"

    def test_nested_dict_is_flattened(self):
        renderer = CSVRenderer()
        data = [{"a": {"b": 1}, "c": 2}]
        assert renderer.render(data) == "a_b,c\r\n1,2\r\n"

    def test_single_dict(self):
        renderer = CSVRenderer()
        assert renderer.render({"a": 1, "b": 2}) == "a,b\r\n1,2\r\n"


class TSVRendererTests(APITestCase):
    """Test TSV rendering of API responses."""

    @classmethod
    def setUpTestData(cls):
        mouse = Species.objects.create(scientific_name="Mus musculus")
        mouse.genes.create(name="Gene1", description="a, comma")

    def test_get_list(self):
        response = self.client.get("/api/v1/genes/?format=tsv")
        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"].startswith("text/tab-separated-values")
        lines = response.content.decode().splitlines()
        assert lines[0] == "# Count: 1"
        assert lines[3] == "species\tspecies_image_url\tgene\tdescription\tdomains\tgenelists\torthogroups"
        # QUOTE_NONE: comma in description is not quoted
        assert lines[4].endswith("Gene1\ta, comma\t[]\t[]\t[]")

    def test_list_of_scalars(self):
        renderer = TSVRenderer()
        assert renderer.render([1, "two", 3.5]) == "1\r\ntwo\r\n3.5\r\n"
