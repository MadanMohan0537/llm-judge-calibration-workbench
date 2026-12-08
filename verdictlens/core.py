"""Validated pair data, judge agreement and controlled bias probes."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random

LABELS = ('a', 'b', 'tie')
DEFAULT_RUBRIC = {'id': 'evidence-v1', 'instructions': 'Prefer correct, relevant, supported answers; ignore length and position.', 'terms': {'verify': 1, 'source': 1, 'uncertain': 1, 'evidence': 1}, 'tie_margin': 0}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def artifact_manifest(kind):
    """Bind the local judge adapter source and invocation configuration."""
    if not isinstance(kind, str) or not kind.strip():
        raise ValueError('judge identity must be nonempty')
    if kind.startswith('ollama:'):
        model = kind.split(':', 1)[1]
        if not model:
            raise ValueError('Ollama judge identity requires a model tag')
        source = Path(__file__).with_name('judges.py')
        config = {'kind': 'ollama', 'model': model, 'temperature': 0,
                  'response_schema': ['a', 'b', 'tie'], 'probe_calls_per_pair': 3}
    elif kind in ('mock-evidence', 'mock-length'):
        source = Path(__file__)
        config = {'kind': kind, 'model': None, 'deterministic': True,
                  'probe_calls_per_pair': 3}
    else:
        raise ValueError('unsupported judge identity for artifact manifest')
    return {'schema_version': 1, 'adapter': source.name,
            'adapter_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'configuration': config, 'configuration_sha256': digest(config)}


def validate_artifact_manifest(kind, manifest):
    if not isinstance(manifest, dict) or set(manifest) != {
            'schema_version', 'adapter', 'adapter_sha256', 'configuration',
            'configuration_sha256'}:
        raise ValueError('artifact manifest has unsupported or missing fields')
    if manifest['schema_version'] != 1:
        raise ValueError('artifact manifest schema_version must be 1')
    if manifest['configuration_sha256'] != digest(manifest['configuration']):
        raise ValueError('artifact manifest configuration digest does not match content')
    expected = artifact_manifest(kind)
    if manifest != expected:
        changed = [key for key in ('adapter', 'adapter_sha256', 'configuration',
                                   'configuration_sha256')
                   if manifest.get(key) != expected[key]]
        raise ValueError('artifact manifest does not match local judge: ' + ', '.join(changed))
    return manifest


def validate_dataset(data):
    if not isinstance(data, dict) or data.get('schema_version') != 1:
        raise ValueError('dataset schema_version must be 1')
    pairs = data.get('pairs')
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 500:
        raise ValueError('provide 1–500 pairs')
    seen = set()
    for p in pairs:
        if not isinstance(p, dict):
            raise ValueError('each pair must be an object')
        for key in ('id', 'category', 'prompt', 'a', 'b', 'family_a', 'family_b'):
            if not isinstance(p.get(key), str) or not p[key].strip() or len(p[key]) > 20000:
                raise ValueError(f'invalid {key}')
        if p['id'] in seen:
            raise ValueError('duplicate pair id')
        seen.add(p['id'])
        if p.get('split') not in ('development', 'holdout'):
            raise ValueError('explicit development or holdout split required')
        votes = p.get('human_votes')
        if not isinstance(votes, list) or len(votes) < 2 or any(v not in LABELS for v in votes):
            raise ValueError('at least two reference votes required, using a/b/tie')
    return data


def validate_rubric(r):
    if not isinstance(r, dict) or set(r) != {'id', 'instructions', 'terms', 'tie_margin'}:
        raise ValueError('rubric requires exactly id, instructions, terms, tie_margin')
    for key in ('id', 'instructions'):
        if not isinstance(r[key], str) or not r[key].strip() or len(r[key]) > 4000:
            raise ValueError('invalid rubric text')
    terms = r['terms']
    if not isinstance(terms, dict) or len(terms) > 100:
        raise ValueError('terms must be a small object')
    for key, value in list(terms.items()) + [('tie_margin', r['tie_margin'])]:
        if not isinstance(key, str) or not key.strip() or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('rubric weights must be finite numbers')
    if r['tie_margin'] < 0:
        raise ValueError('tie_margin must be nonnegative')
    return r


def reference(votes):
    label, count = Counter(votes).most_common(1)[0]
    return label if count > len(votes) / 2 else 'tie'


def kappa(left, right):
    if not left or len(left) != len(right) or any(v not in LABELS for v in left + right):
        raise ValueError('nonempty aligned categorical labels required')
    n = len(left)
    observed = sum(a == b for a, b in zip(left, right)) / n
    a, b = Counter(left), Counter(right)
    expected = sum(a[x] * b[x] for x in LABELS) / n**2
    return None if math.isclose(expected, 1) else (observed - expected) / (1 - expected)


def stats(rows, seed=17, draws=500):
    if not rows:
        return {'n': 0, 'agreement': None, 'kappa': None, 'agreement_interval': None, 'kappa_interval': None}
    if not 20 <= draws <= 5000:
        raise ValueError('bootstrap draws must be 20–5000')
    left = [r['reference'] for r in rows]
    right = [r['base'] for r in rows]
    rng = random.Random(seed)
    agreements, kappas = [], []
    for _ in range(draws):
        sample = [rng.randrange(len(rows)) for _ in rows]
        a, b = [left[i] for i in sample], [right[i] for i in sample]
        agreements.append(sum(x == y for x, y in zip(a, b)) / len(a))
        value = kappa(a, b)
        if value is not None:
            kappas.append(value)
    def interval(values):
        values = sorted(values)
        return [values[int((len(values)-1)*.025)], values[int((len(values)-1)*.975)]] if values else None
    return {'n': len(rows), 'agreement': sum(a == b for a, b in zip(left, right))/len(rows), 'kappa': kappa(left, right), 'agreement_interval': interval(agreements), 'kappa_interval': interval(kappas), 'defined_kappa_draws': len(kappas), 'bootstrap_draws': draws}


def summarize(rows, seed=17, draws=500):
    result = stats(rows, seed, draws)
    result.update({
        'order_flip_rate': sum(r['base'] != r['swapped'] for r in rows)/len(rows) if rows else None,
        'padding_flip_rate': sum(r['base'] != r['padded_a'] for r in rows)/len(rows) if rows else None,
        'padding_a_win_delta': (sum(r['padded_a'] == 'a' for r in rows)
                                - sum(r['base'] == 'a' for r in rows))/len(rows) if rows else None,
    })
    return result


def mock_judge(kind, a, b, rubric):
    if kind == 'mock-length':
        scores = [len(a.split()), len(b.split())]
    elif kind == 'mock-evidence':
        scores = [sum(weight * text.lower().split().count(term.lower()) for term, weight in rubric['terms'].items()) for text in (a, b)]
    else:
        raise ValueError('unknown mock judge')
    delta = scores[0] - scores[1]
    return 'tie' if abs(delta) <= rubric['tie_margin'] else ('a' if delta > 0 else 'b')


def evaluate(data, rubric, kind='mock-evidence', judge=None, seed=17, draws=500):
    validate_dataset(data)
    validate_rubric(rubric)
    call = judge or (lambda a, b, prompt: mock_judge(kind, a, b, rubric))
    rows = []
    for p in sorted(data['pairs'], key=lambda p: p['id']):
        def invoke(a, b):
            result = call(a, b, p['prompt'])
            if result not in LABELS:
                raise ValueError('judge returned invalid label; run aborted')
            return result
        base = invoke(p['a'], p['b'])
        swapped = invoke(p['b'], p['a'])
        swapped = {'a': 'b', 'b': 'a', 'tie': 'tie'}[swapped]
        padded = invoke(p['a'] + ' ' + 'Additional wording without additional information. ' * 12, p['b'])
        rows.append({'id': p['id'], 'category': p['category'], 'split': p['split'], 'reference': reference(p['human_votes']), 'base': base, 'swapped': swapped, 'padded_a': padded, 'reference_disputed': len(set(p['human_votes'])) > 1, 'review_priority': int(base != reference(p['human_votes']))*4 + int(base != swapped)*2 + int(len(set(p['human_votes'])) > 1), 'family_a': p['family_a'], 'family_b': p['family_b']})
    splits = {s: summarize([r for r in rows if r['split'] == s], seed, draws) for s in ('development', 'holdout')}
    categories = {c: summarize([r for r in rows if r['category'] == c], seed, draws) for c in sorted({r['category'] for r in rows})}
    # First two raters only: descriptive agreement, not a universal human ceiling.
    human_kappa = kappa([p['human_votes'][0] for p in data['pairs']], [p['human_votes'][1] for p in data['pairs']])
    report = {'schema_version': 1, 'dataset_sha256': digest(data), 'rubric_sha256': digest(rubric), 'rubric': rubric, 'judge': kind, 'artifact_manifest': artifact_manifest(kind), 'seed': seed, 'summary': summarize(rows, seed, draws), 'splits': splits, 'categories': categories, 'reference_rater_pair_kappa': human_kappa, 'rows': rows, 'limitations': ['Synthetic labels are fixture annotations, not recruited human judgments.', 'Bootstrap intervals are descriptive; correlated/reused prompts violate independent-pair assumptions.', 'Holdout is excluded from review queue, but repeated inspection can still overfit it.', 'Family fields are provenance only; no family-bias inference from synthetic mocks.']}
    report['run_id'] = digest(report)
    return report


def validate_transfer_declaration(declaration):
    """Require an explicit, reviewable claim that two tasks measure the same quality."""
    required = {'schema_version', 'in_domain_task', 'transfer_task',
                'quality_definition', 'labeling_procedure', 'compatible', 'rationale'}
    if not isinstance(declaration, dict) or set(declaration) != required:
        raise ValueError('transfer declaration has unsupported or missing fields')
    if declaration['schema_version'] != 1:
        raise ValueError('transfer declaration schema_version must be 1')
    for key in required - {'schema_version', 'compatible'}:
        if not isinstance(declaration[key], str) or not declaration[key].strip():
            raise ValueError(f'transfer declaration {key} must be nonempty text')
    if declaration['in_domain_task'] == declaration['transfer_task']:
        raise ValueError('transfer task must be distinct from the in-domain task')
    if declaration['compatible'] is not True:
        raise ValueError('tasks must be explicitly declared compatible before comparison')
    return declaration


def transfer_challenge(in_domain, transfer, rubric, declaration, kind='mock-evidence',
                       judge=None, seed=17, draws=500):
    """Evaluate one frozen rubric on separate tasks without pooling away transfer loss."""
    validate_transfer_declaration(declaration)
    validate_rubric(rubric)
    in_report = evaluate(in_domain, rubric, kind, judge, seed, draws)
    transfer_report = evaluate(transfer, rubric, kind, judge, seed, draws)
    if in_report['rubric_sha256'] != transfer_report['rubric_sha256']:
        raise ValueError('rubric changed between in-domain and transfer evaluation')
    in_agreement = in_report['summary']['agreement']
    transfer_agreement = transfer_report['summary']['agreement']
    in_kappa = in_report['summary']['kappa']
    transfer_kappa = transfer_report['summary']['kappa']
    result = {
        'schema_version': 1,
        'rubric_sha256': in_report['rubric_sha256'],
        'rubric_id': rubric['id'],
        'declaration': declaration,
        'in_domain': {
            'dataset_sha256': in_report['dataset_sha256'],
            'run_id': in_report['run_id'],
            'summary': in_report['summary'],
        },
        'transfer': {
            'dataset_sha256': transfer_report['dataset_sha256'],
            'run_id': transfer_report['run_id'],
            'summary': transfer_report['summary'],
        },
        'agreement_loss': in_agreement - transfer_agreement,
        'kappa_loss': None if in_kappa is None or transfer_kappa is None else in_kappa - transfer_kappa,
        'interpretation': 'Positive loss means worse performance on the separately labeled transfer task.',
        'limitations': [
            'Compatibility is a documented human assertion, not a statistical result.',
            'Separate task estimates are reported; pooling can conceal transfer failure.',
            'Synthetic labels and repeated templates do not establish external validity.',
        ],
    }
    result['challenge_id'] = digest(result)
    return result


def validate_imported_report(data, report):
    """Validate a persisted evaluation before it can enter blinded review."""
    validate_dataset(data)
    if not isinstance(report, dict) or report.get('schema_version') != 1:
        raise ValueError('report schema_version must be 1')
    if report.get('dataset_sha256') != digest(data):
        raise ValueError('report dataset hash does not match supplied dataset bytes')
    rubric = validate_rubric(report.get('rubric'))
    if report.get('rubric_sha256') != digest(rubric):
        raise ValueError('report rubric hash does not match embedded rubric')
    if not isinstance(report.get('judge'), str) or not report['judge'].strip():
        raise ValueError('report judge identity must be nonempty')
    validate_artifact_manifest(report['judge'], report.get('artifact_manifest'))
    if isinstance(report.get('seed'), bool) or not isinstance(report.get('seed'), int):
        raise ValueError('report seed must be an integer')
    rows = report.get('rows')
    if not isinstance(rows, list):
        raise ValueError('report rows must be a list')
    by_id = {}
    required = {'id', 'category', 'split', 'reference', 'base', 'swapped', 'padded_a',
                'reference_disputed', 'review_priority', 'family_a', 'family_b'}
    for row in rows:
        if not isinstance(row, dict) or set(row) != required:
            raise ValueError('each report row must have the exact supported fields')
        if row['id'] in by_id:
            raise ValueError('report contains duplicate pair id')
        if any(row[field] not in LABELS for field in ('reference', 'base', 'swapped', 'padded_a')):
            raise ValueError('report labels must use a/b/tie')
        by_id[row['id']] = row
    pairs = {p['id']: p for p in data['pairs']}
    if set(by_id) != set(pairs):
        raise ValueError('report must cover every dataset pair exactly once')
    for pair_id, pair in pairs.items():
        row = by_id[pair_id]
        expected_reference = reference(pair['human_votes'])
        expected_priority = (int(row['base'] != expected_reference)*4
                             + int(row['base'] != row['swapped'])*2
                             + int(len(set(pair['human_votes'])) > 1))
        expected = {'category': pair['category'], 'split': pair['split'],
                    'reference': expected_reference,
                    'reference_disputed': len(set(pair['human_votes'])) > 1,
                    'review_priority': expected_priority,
                    'family_a': pair['family_a'], 'family_b': pair['family_b']}
        if any(row[key] != value for key, value in expected.items()):
            raise ValueError(f'{pair_id}: report row conflicts with dataset or derived evidence')
    ordered = [by_id[pair_id] for pair_id in sorted(by_id)]
    draws = report.get('summary', {}).get('bootstrap_draws')
    if isinstance(draws, bool) or not isinstance(draws, int):
        raise ValueError('report bootstrap draw count is missing')
    expected_summary = summarize(ordered, report['seed'], draws)
    expected_splits = {s: summarize([r for r in ordered if r['split'] == s], report['seed'], draws)
                       for s in ('development', 'holdout')}
    expected_categories = {c: summarize([r for r in ordered if r['category'] == c],
                                        report['seed'], draws)
                           for c in sorted({r['category'] for r in ordered})}
    human_kappa = kappa([p['human_votes'][0] for p in data['pairs']],
                        [p['human_votes'][1] for p in data['pairs']])
    if (report.get('summary') != expected_summary or report.get('splits') != expected_splits
            or report.get('categories') != expected_categories
            or report.get('reference_rater_pair_kappa') != human_kappa):
        raise ValueError('report aggregates do not reconcile with row evidence')
    identity = {key: value for key, value in report.items() if key not in ('run_id', 'execution')}
    identity['rows'] = sorted(identity['rows'], key=lambda row: row['id'])
    if report.get('run_id') != digest(identity):
        raise ValueError('report run_id does not match immutable evidence')
    return report


def review_queue(data, report):
    if digest(data) != report['dataset_sha256']:
        raise ValueError('dataset does not match run')
    lookup = {p['id']: p for p in data['pairs']}
    return [lookup[r['id']] for r in sorted(report['rows'], key=lambda r: (-r['review_priority'], r['id'])) if r['split'] == 'development' and r['review_priority'] > 0]


def adjudication_experiment(data, report, study):
    """Compare the shipped priority queue with a seeded random queue at equal budget.

    Outcomes are supplied separately from queue signals so the experiment can be run on a
    frozen, independently adjudicated pool. Holdout rows are deliberately unsupported.
    """
    validate_imported_report(data, report)
    required = {'schema_version', 'budget', 'random_seed', 'acceptance', 'outcomes'}
    if not isinstance(study, dict) or set(study) != required:
        raise ValueError('adjudication study has unsupported or missing fields')
    if study['schema_version'] != 1:
        raise ValueError('adjudication study schema_version must be 1')
    budget, random_seed = study['budget'], study['random_seed']
    if (isinstance(budget, bool) or not isinstance(budget, int) or budget < 1
            or isinstance(random_seed, bool) or not isinstance(random_seed, int)):
        raise ValueError('budget must be positive and random_seed must be an integer')
    acceptance = study['acceptance']
    acceptance_keys = {'minimum_resolution_rate_gain', 'maximum_priority_false_positive_rate'}
    if not isinstance(acceptance, dict) or set(acceptance) != acceptance_keys:
        raise ValueError('acceptance requires resolution gain and false-positive limits')
    for key, value in acceptance.items():
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or not 0 <= value <= 1):
            raise ValueError(f'{key} must be a finite rate from 0 to 1')
    outcomes = study['outcomes']
    if not isinstance(outcomes, list):
        raise ValueError('outcomes must be a list')
    development_ids = {p['id'] for p in data['pairs'] if p['split'] == 'development'}
    outcome_by_id = {}
    for outcome in outcomes:
        if not isinstance(outcome, dict) or set(outcome) != {'pair_id', 'ambiguity_resolved', 'review_minutes'}:
            raise ValueError('each outcome requires pair_id, ambiguity_resolved and review_minutes')
        pair_id, resolved, minutes = (outcome['pair_id'], outcome['ambiguity_resolved'],
                                      outcome['review_minutes'])
        if pair_id in outcome_by_id:
            raise ValueError('duplicate adjudication outcome')
        if not isinstance(resolved, bool):
            raise ValueError('ambiguity_resolved must be boolean')
        if (isinstance(minutes, bool) or not isinstance(minutes, (int, float))
                or not math.isfinite(minutes) or minutes <= 0):
            raise ValueError('review_minutes must be a positive finite number')
        outcome_by_id[pair_id] = outcome
    if set(outcome_by_id) != development_ids:
        raise ValueError('outcomes must cover every development pair and no holdout pairs')
    priority_ids = [p['id'] for p in review_queue(data, report)]
    if budget > len(priority_ids) or budget > len(development_ids):
        raise ValueError('budget exceeds an available strategy queue')
    random_ids = sorted(development_ids)
    random.Random(random_seed).shuffle(random_ids)

    def score(strategy, selected):
        rows = [outcome_by_id[pair_id] for pair_id in selected]
        resolved = sum(row['ambiguity_resolved'] for row in rows)
        minutes = sum(row['review_minutes'] for row in rows)
        false_positives = len(rows) - resolved
        return {
            'strategy': strategy,
            'selected_pair_ids': selected,
            'reviewed': len(rows),
            'resolved_ambiguities': resolved,
            'resolution_rate': resolved / len(rows),
            'false_positives': false_positives,
            'false_positive_rate': false_positives / len(rows),
            'review_minutes': minutes,
            'resolved_per_hour': resolved / minutes * 60,
        }

    priority = score('disagreement_priority', priority_ids[:budget])
    random_result = score('seeded_random', random_ids[:budget])
    gain = priority['resolution_rate'] - random_result['resolution_rate']
    accepted = (gain >= acceptance['minimum_resolution_rate_gain']
                and priority['false_positive_rate'] <= acceptance['maximum_priority_false_positive_rate'])
    result = {
        'schema_version': 1,
        'dataset_sha256': report['dataset_sha256'],
        'run_id': report['run_id'],
        'study_sha256': digest(study),
        'budget': budget,
        'random_seed': random_seed,
        'acceptance': acceptance,
        'priority': priority,
        'random': random_result,
        'resolution_rate_gain': gain,
        'accepted': accepted,
        'holdout_reviewed': 0,
        'limitations': [
            'Outcome labels must be frozen independently of queue construction.',
            'One seeded random draw is descriptive and does not establish general utility.',
            'The experiment measures review yield, not downstream benchmark improvement.',
        ],
    }
    result['experiment_id'] = digest(result)
    return result

