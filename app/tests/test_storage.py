"""Test the custom static files storage backend."""

import tempfile

from django.core.files.base import ContentFile
from django.test import TestCase

from config.storage import JSModuleManifestStorage


class JSModuleManifestStorageTest(TestCase):
    """Test that Bun chunks (already hashed by Bun) are copied, not re-hashed, in post_process."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.storage = JSModuleManifestStorage(location=tmp.name)

    def test_post_process_copies_bun_chunk_to_hashed_name(self):
        self.storage.save("app/chunk-abc123.js", ContentFile("chunk content"))
        self.storage.save("app/index.js", ContentFile("console.log(1)"))

        paths = {
            "app/chunk-abc123.js": (self.storage, "app/chunk-abc123.js"),
            "app/index.js": (self.storage, "app/index.js"),
        }
        results = list(self.storage.post_process(paths))
        renamed = {
            name: hashed_name for name, hashed_name, processed in results if not isinstance(processed, Exception)
        }

        # The regular file is hashed
        assert renamed["app/index.js"] != "app/index.js"
        # The chunk is not re-hashed by the manifest process, but copied to its hashed name
        assert "app/chunk-abc123.js" not in renamed
        hashed_chunk = self.storage.hashed_name("app/chunk-abc123.js")
        assert self.storage.exists(hashed_chunk)
        assert self.storage.exists("app/chunk-abc123.js")

    def test_post_process_keeps_existing_hashed_chunk(self):
        self.storage.save("app/chunk-abc123.js", ContentFile("chunk content"))
        hashed_chunk = self.storage.hashed_name("app/chunk-abc123.js")
        self.storage.save(hashed_chunk, ContentFile("previous copy"))

        paths = {"app/chunk-abc123.js": (self.storage, "app/chunk-abc123.js")}
        list(self.storage.post_process(paths))

        with self.storage.open(hashed_chunk) as existing:
            assert existing.read() == b"previous copy"
