import copy
import json
from pathlib import Path
import tempfile
import unittest

from verdictlens.__main__ import main
from verdictlens.core import DEFAULT_RUBRIC, adjudication_experiment, evaluate

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT/'examples/synthetic_pairs.json').read_text())
STUDY = json.loads((ROOT/'examples/adjudication_study.json').read_text())


class AdjudicationExperimentTests(unittest.TestCase):
    def setUp(self):
        self.report = evaluate(DATA, DEFAULT_RUBRIC, draws=20)

    def test_equal_budget_comparison_is_reproducible(self):
        result = adjudication_experiment(DATA, self.report, STUDY)
        self.assertEqual(result['priority']['reviewed'], 4)
        self.assertEqual(result['random']['reviewed'], 4)
        self.assertEqual(result['priority']['resolved_ambiguities'], 4)
        self.assertEqual(result['random']['resolved_ambiguities'], 0)
        self.assertEqual(result['resolution_rate_gain'], 1)
        self.assertTrue(result['accepted'])
        self.assertEqual(result['holdout_reviewed'], 0)
        self.assertEqual(result, adjudication_experiment(DATA, self.report, STUDY))

    def test_outcomes_must_cover_only_the_development_pool(self):
        missing = copy.deepcopy(STUDY)
        missing['outcomes'].pop()
        with self.assertRaisesRegex(ValueError, 'every development'):
            adjudication_experiment(DATA, self.report, missing)
        leaked = copy.deepcopy(STUDY)
        leaked['outcomes'][0]['pair_id'] = 'pair-17'
        with self.assertRaisesRegex(ValueError, 'no holdout'):
            adjudication_experiment(DATA, self.report, leaked)

    def test_predeclared_thresholds_control_acceptance(self):
        study = copy.deepcopy(STUDY)
        study['outcomes'][3]['ambiguity_resolved'] = False
        study['acceptance']['maximum_priority_false_positive_rate'] = 0
        result = adjudication_experiment(DATA, self.report, study)
        self.assertFalse(result['accepted'])
        self.assertEqual(result['priority']['false_positives'], 1)

    def test_invalid_budget_and_outcome_values_are_rejected(self):
        for mutate in (
            lambda study: study.update(budget=99),
            lambda study: study['outcomes'][0].update(review_minutes=0),
            lambda study: study['outcomes'][0].update(ambiguity_resolved='yes'),
        ):
            study = copy.deepcopy(STUDY)
            mutate(study)
            with self.assertRaises(ValueError):
                adjudication_experiment(DATA, self.report, study)

    def test_cli_writes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp)/'report.json'
            study = Path(tmp)/'study.json'
            out = Path(tmp)/'experiment.json'
            report.write_text(json.dumps(self.report))
            study.write_text(json.dumps(STUDY))
            code = main(['adjudication-experiment', '--data', str(ROOT/'examples/synthetic_pairs.json'),
                         '--report', str(report), '--study', str(study), '--out', str(out)])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out.read_text())['experiment_id'])


if __name__ == '__main__':
    unittest.main()
