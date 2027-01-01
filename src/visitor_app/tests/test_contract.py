"""The published extension must point to real handlers and preserve partial updates."""

import json
from pathlib import Path
from uuid import uuid4

from django.test import SimpleTestCase
from django.urls import resolve


class ExtensionContractTests(SimpleTestCase):
    def test_openapi_paths_resolve_to_implemented_methods(self):
        document = json.loads((Path(__file__).resolve().parents[3] /
                               "docs/contracts/phase1-registration-v1.openapi.json").read_text())
        self.assertEqual(document["openapi"], "3.0.3")
        identifiers = {name: str(uuid4()) for name in ("tenant_id", "gate_id", "pk", "upload_id")}
        for path, methods in document["paths"].items():
            with self.subTest(path=path):
                view = resolve("/api/v1" + path.format(**identifiers)).func.view_class
                for method in methods:
                    self.assertTrue(callable(getattr(view, method, None)), (path, method))
        self.assertNotIn("required", document["components"]["schemas"]["PartialMasterSerializer"])
