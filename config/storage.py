"""Custom static files storage backend for Django."""

import re

from django.contrib.staticfiles.storage import ManifestStaticFilesStorage

# Exclude Bun chunks, they are already hashed
_BUN_CHUNK_RE = re.compile(r".*/chunk-[^/]+\.js$")


class JSModuleManifestStorage(ManifestStaticFilesStorage):
    # Rewrite JavaScript module imports for static files with hashed filenames
    support_js_module_import_aggregation = True

    # Increase number of passes required to propagate content-hashes upward (default is 5)
    max_post_process_passes = 15

    def post_process(self, paths, **kwargs):
        # Avoid processing Bun chunks (already hashed by Bun)
        chunks = {n: paths[n] for n in paths if _BUN_CHUNK_RE.match(n)}
        rest = {n: paths[n] for n in paths if n not in chunks}
        for name, (storage, path) in chunks.items():
            hashed_name = self.hashed_name(name)
            if not self.exists(hashed_name):
                with storage.open(path) as original_file:
                    self._save(hashed_name, original_file)
        yield from super().post_process(rest, **kwargs)
