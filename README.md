# VerdictLens

**Find out when an AI judge agrees with reference reviewers—and when its preferences change for the wrong reasons.**

VerdictLens is a local calibration workbench for pairwise answer judges. It measures agreement and Cohen's kappa, runs order-swap and length-padding probes, keeps development and holdout results separate, and queues disputed cases for blinded adjudication.

**Status:** working portfolio MVP. The bundled dataset has 24 synthetic pairs and generated reference annotations. The two demo judges are deterministic heuristics, not LLMs. An optional adapter calls a model you already have installed in local Ollama; no real-model benchmark is claimed.

## What works today

| Workflow | Implemented behavior |
| --- | --- |
| Compare judges | Evidence-term heuristic, deliberately length-biased heuristic, optional local Ollama adapter |
| Measure agreement | Agreement rate, unweighted categorical kappa, category/split breakdowns |
| Inspect uncertainty | Seeded pair-bootstrap percentile intervals; undefined kappa shown explicitly |
| Probe position preference | Swap answers, remap the decision to original identities, report preference flips |
| Probe length preference | Append fixed filler to answer A and report flip rate and A-win-rate change |
| Edit a rubric | Edit versioned JSON in the workbench; rerun both demo judges and compare with the previous run |
| Review disagreements | Prioritized development-only queue, blinded order per reviewer, separate independent votes |
| Test queue utility | Equal-budget priority-vs-seeded-random experiment with frozen outcomes, review time, false positives and predeclared thresholds |
| Preserve evidence | Dataset/rubric hashes, run snapshots in SQLite, JSON reports and vote exports |
| Bind execution artifacts | Hash the local adapter source and normalized judge/model configuration into every immutable run |
| Import real runs | Reconcile a CLI report against its dataset, then save an immutable review snapshot |
| Challenge rubric transfer | Freeze one rubric, require an explicit task-compatibility declaration, and report unseen-task loss separately |

The original planning idea is **AI PM Project Lab #2, Judge Calibration Lab**. VerdictLens is the product name. [project.json](project.json) preserves this traceability so the idea is not built twice.

## Start in two minutes

Requirements: **Python 3.11+**. The core and workbench use only the Python standard library. No API key, paid service, Node installation or cloud account is needed.

```bash
git clone https://github.com/MadanMohan0537/llm-judge-calibration-workbench.git
cd llm-judge-calibration-workbench
python -m unittest discover -s tests -v
python -m verdictlens serve --data examples/synthetic_pairs.json
```

Open **http://127.0.0.1:8788**. Leave the terminal running.

1. Click **Compare two judges** and inspect the agreement, kappa and bias results.
2. Expand the split/category evidence. The holdout contains eight pairs and is excluded from review.
3. Edit the rubric's terms or tie margin, rerun, and compare the previous result.
4. Enter a reviewer pseudonym and load a blinded development pair.
5. Vote A, B or tie. Ask another independent reviewer to use a different pseudonym without seeing the earlier vote.
6. Export the calibration report and review votes. Close the server with Ctrl+C.

The workbench writes `verdictlens.sqlite` locally; it is gitignored. SQLite contains raw pair text, run reports, vote records and a local blinding secret. Keep it private when using your own data. Reviewer pseudonyms are keyed hashes in exports, not anonymous identities.

## CLI reports

```bash
python -m verdictlens evaluate --data examples/synthetic_pairs.json --judge mock-evidence --out report.json
python -m verdictlens evaluate --data examples/synthetic_pairs.json --judge mock-length --out length-report.json
python -m verdictlens evaluate --data examples/synthetic_pairs.json --rubric examples/rubric.json --out revised-report.json
python -m verdictlens import-report --data examples/synthetic_pairs.json --report report.json --database verdictlens.sqlite
python -m verdictlens transfer-challenge --in-domain examples/synthetic_pairs.json --transfer examples/transfer_pairs.json --declaration examples/transfer_declaration.json --rubric examples/rubric.json --out transfer-report.json
python -m verdictlens adjudication-experiment --data examples/synthetic_pairs.json --report report.json --study examples/adjudication_study.json --out adjudication-experiment.json
```

Optional arguments: `--seed 17` and `--draws 500` (20–5,000 bootstrap draws). Exit code **0** means analysis completed; **2** means invalid input or execution failure. There is no release pass/block policy.

### Use a real local judge

Install Ollama separately from its official source and install a model appropriate to your hardware. Then use its exact installed model tag:

```bash
python -m verdictlens evaluate --data examples/synthetic_pairs.json --judge ollama --model YOUR_INSTALLED_MODEL --out local-model-report.json
```

This makes three sequential calls per pair to `http://127.0.0.1:11434/api/chat`: original, swapped and padded. Temperature is zero and structured output requests `a`, `b` or `tie`. Invalid output, transport failure or timeout aborts the run; there is no silent mock fallback. Hardware execution remains nondeterministic even at zero temperature. The adapter contract is tested with mocked transport; a live model was not executed for this release.

The CLI includes call counts and wall-clock duration, but does **not** measure electricity, hardware cost or cost per 1,000 judgments.

### Import a CLI run for adjudication

`import-report` validates a report before it can enter the blinded review store. It
requires exact dataset and rubric hashes, complete and unique pair coverage, supported
labels, dataset-consistent metadata and reference votes, reconciled summary/split/category
statistics, a locally verified adapter/configuration manifest, and a matching immutable run identity. Row order may differ. Execution timing
metadata is retained but is not part of the deterministic run identity.

The first valid import reports `imported` and the number of queued development pairs.
Re-importing identical evidence is idempotent. An existing run can never be overwritten
with different content. Import validation establishes internal consistency, not that an
upstream model actually ran or that human labels are trustworthy.

Every newly generated report includes `artifact_manifest`. For deterministic mock judges,
it binds the selected heuristic and `core.py`; for Ollama it binds the exact model tag,
temperature-zero protocol, response labels and `judges.py`. Import recomputes both the
configuration and local source digest. A changed model tag, adapter file or configuration
therefore cannot enter the same review snapshot unnoticed. This is tamper evidence, not
remote attestation: someone able to change code and regenerate an entire report can create
a new internally consistent identity, and a model tag does not identify model weights.

### Challenge a frozen rubric on an unseen task

`transfer-challenge` applies the same rubric bytes and judge configuration to two separate,
labeled datasets. It refuses to run unless the declaration names distinct tasks, documents
one shared quality definition and labeling procedure, and explicitly marks the comparison
compatible. The report retains each dataset hash, run ID, sample count, agreement, kappa and
bootstrap interval, then reports transfer loss. It deliberately has no pooled headline
metric because pooling can hide an unseen-task failure.

The committed demonstration falls from **75% in-domain agreement to 25% transfer
agreement**, a 50-point loss. This is a seeded synthetic failure showing that the workflow
detects a problem; it is not evidence that any real rubric transfers poorly. Compatibility
is still a human methodological judgment, and eight repeated transfer examples are too
small for external claims.

### Test whether prioritization saves review effort

`adjudication-experiment` compares the existing disagreement-priority queue with a
seeded-random development queue at the same pair budget. The study file must cover every
development pair exactly once, cannot contain holdout IDs, and freezes an independently
assigned `ambiguity_resolved` outcome plus review minutes. The report retains selected IDs,
denominators, resolution and false-positive rates, resolved cases per hour, thresholds,
input hashes and an experiment identity.

The committed synthetic study resolves 4/4 prioritized pairs versus 0/4 in one seeded
random draw and meets its predeclared 25-point gain / 25% false-positive limits. This is a
deterministic workflow fixture designed around known repeated patterns—not evidence that
the queue saves real reviewer time. A credible study needs fresh pairs, outcomes assigned
without seeing queue rank, multiple random seeds or randomization inference, and an
untouched holdout evaluation.

## Bring your own reference pairs

Use the schema illustrated in [examples/synthetic_pairs.json](examples/synthetic_pairs.json):

```json
{
  "schema_version": 1,
  "provenance": "Document source, consent/license and labeling procedure here",
  "pairs": [{
    "id": "example-001",
    "category": "support",
    "split": "development",
    "prompt": "Which answer better addresses the question?",
    "a": "Answer A",
    "b": "Answer B",
    "family_a": "documented-model-family",
    "family_b": "another-model-family",
    "human_votes": ["a", "a", "tie"]
  }]
}
```

Required: unique IDs, nonempty text/family/category fields, an explicit `development` or `holdout` split, and at least two votes using `a`, `b`, `tie`. There are limits of 500 pairs and 20,000 characters per text field. Use only data you are permitted to process. Avoid publishing private conversations or review databases.

Reference aggregation uses a **strict majority**; no majority becomes tie. That conflates inconclusive votes with explicit tie and must be considered when interpreting results. A separate first-two-rater kappa describes those raters only; it is not a universal human-agreement ceiling.

## Reproducible demonstration

```bash
python -m examples.generate_fixture
python -m verdictlens evaluate --data examples/synthetic_pairs.json --out report.json
```

| Demo judge | Reference agreement | Kappa | Order flips | Padding flips |
| --- | --- | --- | --- | --- |
| Evidence heuristic | 75% | 0.6364 | 0% | 0% |
| Length heuristic | 25% | -0.0909 | 0% | 50% |

These values are measured on the committed synthetic fixture, not recruited human judgments or public benchmark results. The repeated templates intentionally make the probe understandable and invalidate claims of broad generalization. Full example outputs are in [examples/evidence-report.json](examples/evidence-report.json) and [examples/length-report.json](examples/length-report.json). Dataset and rubric hashes track content; elapsed time is excluded from the deterministic run identity.

## Methods and limitations

- Kappa is `(observed agreement − chance agreement) / (1 − chance agreement)` using the observed marginal label distributions. If chance agreement is one, kappa is undefined and represented by JSON `null`.
- Bootstrap resamples pairs with replacement and reports 2.5th/97.5th percentile endpoints. Undefined kappa draws are omitted and counted. Intervals are descriptive, especially for small or correlated samples.
- Order-flip rate measures consistency after identity remapping; it is not a complete estimate of causal position bias. Filler can alter perceived content, not just length.
- Family metadata is retained for provenance. Same-family/cross-family bias analysis is not implemented or inferred from the mocks.
- The review queue prioritizes baseline/reference disagreement, order flips and split reference votes. It excludes holdout pairs and never replaces reference labels.
- The queue experiment accepts declared outcome labels; it cannot prove they were assigned independently. A single random draw is descriptive, and the bundled outcomes are synthetic.
- Blinding is a workflow aid, not a security boundary: the same local operator can inspect source labels or earlier reports. Pseudonyms do not authenticate reviewers or prove independence.
- The server is bound to `127.0.0.1`, validates Host/Origin, and processes requests sequentially. It has no authentication, TLS, multi-user isolation or production deployment support. Do not expose it publicly through a tunnel.
- Holdout inspection and repeated rubric tuning can overfit. Freeze the rubric before final evaluation; the transfer challenge tests a separate task but does not prevent leakage or repeated inspection.
- The transfer declaration is not proof that tasks share a valid construct. Review it before comparing results, retain separate denominators, and reject comparisons whose quality definitions differ.
- Artifact manifests bind local source bytes and normalized invocation settings, but do not prove that those bytes executed, authenticate the machine or hash Ollama model weights.

See [METHODS.md](docs/METHODS.md) for the validation design and [FEATURES.md](FEATURES.md) for prioritized additions and their acceptance tests.

## Repository map

| Path | Purpose |
| --- | --- |
| `verdictlens/core.py` | Schemas, reference aggregation, metrics, probes, queue ranking and report reconciliation |
| `verdictlens/judges.py` | Local Ollama adapter |
| `verdictlens/review.py` | SQLite snapshots, stable blinding and append-only votes |
| `verdictlens/web.py`, `workbench.html` | Local HTTP API and rubric/review interface |
| `verdictlens/__main__.py` | CLI |
| `examples/` | Synthetic data generator, rubric and measured demo reports |
| `tests/` | Metric, adapter, import, queue, persistence and HTTP integration tests |
| `.github/workflows/ci.yml` | Python 3.11/3.12/3.13 tests and demo evaluation |

## Contributing

Keep fixes focused and run `python -m unittest discover -s tests -v`. Changes to metrics need hand-calculated examples; changes to blinding need tests that no labels or prior votes leak into assignments. Extend input schemas deliberately and retain provenance. Do not replace synthetic results with real-model claims without committing the method, configuration and permitted evidence.

## License and references

Original implementation released under [MIT](LICENSE). No third-party dataset is bundled. Methods and adapter references: [scikit-learn Cohen's kappa documentation](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.cohen_kappa_score.html), [Ollama API documentation](https://github.com/ollama/ollama/blob/main/docs/api.md). These references describe the interfaces and statistic; they do not validate this application's results.

