# Validation and interpretation

The fixture was generated from four repeated answer patterns, cycled across three categories. The first 16 pairs are development and the last eight are holdout. Reference annotations are authored synthetic values; no human study or live model run occurred. A category name does not turn a repeated template into independent domain evidence.

The evidence heuristic counts configured terms. The length heuristic intentionally rewards token count. This establishes that the harness can reveal a known length defect, not that either heuristic evaluates answer quality well. The order-biased test double always selects displayed A; identity remapping must report a 100% order flip rate.

Kappa tests include perfect agreement, perfect reversal and undefined single-label marginals. Reordering preserves statistics while the exact dataset-content hash changes. Bootstrap resamples the paired reference/judge observations together. Undefined draws are excluded explicitly. Samples are not adjusted for repeated prompts, human correlation or finite repeated model-run variance.

Review tests verify response field boundaries, per-reviewer stable order, canonical vote mapping, persistence after restart, immutable repeat votes and held-out exclusion. The HTTP integration test executes page load, evaluation, assignment, vote and export against a real loopback HTTP server. These demonstrate behavior; they do not measure reviewer productivity or ensure independent reviewers.

The optional Ollama adapter is tested using transport mocks for its request and result contract. No live model is installed or used in this release, so latency, model reliability and hardware cost are unmeasured. A failed model request aborts the run instead of contaminating results with a deterministic fallback.

Imported reports are checked against the complete dataset and embedded rubric. Row
coverage, derived reference fields, review priority, all reported aggregates and the
deterministic run identity must reconcile. Row ordering is intentionally normalized.
The artifact manifest separately hashes normalized judge/model configuration and the local
adapter source selected by that configuration. Import recomputes both values before storing
the snapshot. A configuration edit with an old digest, a recomputed manifest for the wrong
judge or a changed adapter digest is rejected. This is an integrity check within a
self-contained local artifact, not a signature, remote attestation, model-weight digest or
proof that a model or human reviewer produced the values.

The rubric-transfer challenge evaluates both datasets with one validated rubric object and
records its hash once. A required compatibility declaration names distinct tasks, one
shared quality definition, the labeling procedure and a rationale. The tool refuses an
explicitly incompatible comparison and never produces a pooled headline metric. The
committed transfer fixture intentionally yields 25% agreement versus 75% in-domain, but
its eight rows repeat four authored patterns. This verifies loss accounting and refusal
behavior, not construct compatibility, statistical power or external transfer quality.

The adjudication experiment validates the source report first, then requires one frozen
outcome for every development pair and rejects holdout IDs. It selects the highest-ranked
eligible pairs and a seeded shuffle of the full development pool at the same budget. Each
arm reports selected IDs, resolved ambiguities, false positives, minutes and resolved cases
per hour. Acceptance uses thresholds stored in the study before scoring. The committed
outcomes deliberately match four repeated disagreement patterns, so the 4/4 versus 0/4
result verifies accounting and leakage controls only. It is neither independent annotation
nor an estimate of real-world effect size; one random seed is especially unstable.

Before a real study: choose a permitted public or freshly authored dataset; document rater identity/procedure separately from public exports; freeze rubric and split; blind reviewers; predeclare sample size and decision thresholds; compare with a random review control; report per-category denominators and uncertainty. For transfer, have subject-matter reviewers approve construct compatibility before labels are inspected and keep task estimates separate. Do not interpret the synthetic 0.6364 kappa or 50-point transfer loss as validation for a real deployment.
For queue utility, collect outcomes without revealing rank, retain time capture, run enough random allocations to quantify selection variance, and test any post-adjudication improvement only on untouched holdout data.

