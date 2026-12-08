import copy
import json
from pathlib import Path
import unittest

from verdictlens.core import (DEFAULT_RUBRIC, artifact_manifest, evaluate,
                              validate_artifact_manifest,
                              validate_imported_report)


ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'examples/synthetic_pairs.json').read_text())


class ArtifactManifestTests(unittest.TestCase):
    def setUp(self):
        self.report = evaluate(DATA, DEFAULT_RUBRIC, draws=20)

    def test_evaluation_binds_local_adapter_and_configuration(self):
        manifest = self.report['artifact_manifest']
        self.assertEqual('core.py', manifest['adapter'])
        self.assertEqual('mock-evidence', manifest['configuration']['kind'])
        self.assertEqual(64, len(manifest['adapter_sha256']))
        validate_artifact_manifest(self.report['judge'], manifest)

    def test_configuration_mutation_is_rejected(self):
        report = copy.deepcopy(self.report)
        report['artifact_manifest']['configuration']['kind'] = 'mock-length'
        with self.assertRaisesRegex(ValueError, 'configuration digest'):
            validate_imported_report(DATA, report)

    def test_recomputed_digest_cannot_hide_wrong_configuration(self):
        report = copy.deepcopy(self.report)
        wrong = artifact_manifest('mock-length')
        report['artifact_manifest'] = wrong
        with self.assertRaisesRegex(ValueError, 'does not match local judge'):
            validate_imported_report(DATA, report)

    def test_adapter_digest_mutation_is_rejected(self):
        report = copy.deepcopy(self.report)
        report['artifact_manifest']['adapter_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'does not match local judge'):
            validate_imported_report(DATA, report)

    def test_missing_manifest_is_rejected(self):
        report = copy.deepcopy(self.report)
        del report['artifact_manifest']
        with self.assertRaisesRegex(ValueError, 'artifact manifest'):
            validate_imported_report(DATA, report)

    def test_ollama_manifest_binds_model_tag(self):
        manifest = artifact_manifest('ollama:llama3.2:latest')
        self.assertEqual('llama3.2:latest', manifest['configuration']['model'])
        self.assertEqual('judges.py', manifest['adapter'])


if __name__ == '__main__':
    unittest.main()
