import copy
import json
from pathlib import Path
import tempfile
import unittest

from verdictlens.__main__ import main
from verdictlens.core import DEFAULT_RUBRIC, digest, transfer_challenge

ROOT = Path(__file__).resolve().parents[1]
IN_DOMAIN = json.loads((ROOT/'examples/synthetic_pairs.json').read_text())
TRANSFER = json.loads((ROOT/'examples/transfer_pairs.json').read_text())
DECLARATION = json.loads((ROOT/'examples/transfer_declaration.json').read_text())


class TransferChallengeTests(unittest.TestCase):
    def test_seeded_transfer_loss_is_reported_separately(self):
        result = transfer_challenge(IN_DOMAIN, TRANSFER, DEFAULT_RUBRIC,
                                    DECLARATION, draws=20)
        self.assertEqual(result['in_domain']['summary']['agreement'], .75)
        self.assertEqual(result['transfer']['summary']['agreement'], .25)
        self.assertEqual(result['agreement_loss'], .5)
        self.assertNotIn('pooled', result)

    def test_incompatible_tasks_are_refused(self):
        declaration = dict(DECLARATION, compatible=False)
        with self.assertRaisesRegex(ValueError, 'compatible'):
            transfer_challenge(IN_DOMAIN, TRANSFER, DEFAULT_RUBRIC,
                               declaration, draws=20)

    def test_same_task_and_malformed_declaration_are_refused(self):
        same = dict(DECLARATION, transfer_task=DECLARATION['in_domain_task'])
        with self.assertRaisesRegex(ValueError, 'distinct'):
            transfer_challenge(IN_DOMAIN, TRANSFER, DEFAULT_RUBRIC, same, draws=20)
        extra = dict(DECLARATION, unreviewed=True)
        with self.assertRaisesRegex(ValueError, 'unsupported'):
            transfer_challenge(IN_DOMAIN, TRANSFER, DEFAULT_RUBRIC, extra, draws=20)

    def test_rubric_is_frozen_in_both_runs(self):
        result = transfer_challenge(IN_DOMAIN, TRANSFER, DEFAULT_RUBRIC,
                                    DECLARATION, draws=20)
        self.assertEqual(result['rubric_sha256'], digest(DEFAULT_RUBRIC))
        self.assertNotEqual(result['in_domain']['dataset_sha256'],
                            result['transfer']['dataset_sha256'])

    def test_cli_writes_reproducible_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'transfer.json'
            code = main(['transfer-challenge', '--in-domain', str(ROOT/'examples/synthetic_pairs.json'),
                         '--transfer', str(ROOT/'examples/transfer_pairs.json'),
                         '--declaration', str(ROOT/'examples/transfer_declaration.json'),
                         '--rubric', str(ROOT/'examples/rubric.json'), '--draws', '20',
                         '--out', str(out)])
            self.assertEqual(code, 0)
            report = json.loads(out.read_text())
            self.assertEqual(report['agreement_loss'], .5)
            self.assertTrue(report['challenge_id'])


if __name__ == '__main__':
    unittest.main()
