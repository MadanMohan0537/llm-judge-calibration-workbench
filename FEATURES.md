# VerdictLens feature decisions and backlog

Base traceability: AI PM Project Lab #2, Judge Calibration Lab. Priorities are decisions for the current MVP, not delivery promises. October 5, 2026.

## Implemented baseline

Pairwise reference loader, two deterministic judges, optional local Ollama calls, categorical agreement/kappa, category and split breakdowns, bootstrap intervals, order/length probes, rubric reruns and JSON reports. Synthetic provenance is explicit. Public dataset adapters, live-model benchmarks, family-bias analysis and deployment are not complete.

## P1 — Blinded adjudication workbench and utility harness: implemented November 22, 2026

**Problem/trigger:** evaluator builders spend reviewer time on obvious pairs while disagreements remain unresolved.

**Behavior:** prioritize development disagreements, order flips and split reference votes; randomize answer order per reviewer; hide labels and prior votes; retain independent votes separately without changing the frozen reference dataset. Persist across restarts and reject repeat votes from the same pseudonym.

**Dependencies:** validated pairs, immutable run snapshots, HMAC blinding secret, SQLite and independently participating reviewers. No hosted service.

**Success tests:** labels/metadata absent from assignments; canonical mapping restores the chosen original answer; independent votes persist; duplicate votes preserve the original; holdout and mismatched datasets never enter the queue. The new experiment enforces equal budgets, complete development-only outcomes, seeded reproducibility and predeclared gain/false-positive limits. These tests pass.

**Benefit experiment:** the executable harness and synthetic demonstration now exist. The fixture reports 4/4 resolved priority cases versus 0/4 for one random draw, but the outcomes were authored to exercise the method. A fresh blinded reviewer study, repeated random allocations and untouched holdout evaluation remain required before making an efficiency claim.

**Risk/tradeoff:** selective adjudication biases the reviewed pool; separate it from the benchmark. Pseudonyms do not ensure independent people, and a local operator can reveal hidden labels.

## P2 — Rubric transfer challenge: implemented November 6, 2026

**Problem:** a rubric optimized for support answers may fail on research answers.

**Behavior:** freeze the rubric hash, evaluate a separately labeled task and show in-domain versus transfer agreement and kappa loss. Require an explicit compatibility declaration and retain separate dataset hashes, run identities, denominators and intervals. No pooled headline metric is produced.

**Dependencies:** compatible quality definitions, an unseen task, separately acquired labels and sufficient sample size. The committed fixture is synthetic and demonstrates behavior only; it does not satisfy an independent-labeling study.

**Success test:** incompatible or same-task declarations are refused; the rubric hash is frozen; the seeded fixture's 75% to 25% agreement loss remains explicit and unpooled. Five focused tests and the CI command cover the workflow.

**Risk/tradeoff:** task differences can make the metric misleading, and `compatible: true` is only a documented assertion. Prefer an expert compatibility review over automatic cross-domain rankings. A real study still needs independently acquired labels and a predeclared sample size.

## New P1 — Immutable real-run import: implemented October 21, 2026

**Problem:** CLI Ollama evidence cannot yet enter the UI review workflow.

**Behavior:** import a report only when its dataset/rubric hashes, exact row coverage,
labels, dataset-derived fields, aggregates, judge identity and deterministic run identity
validate. Row order is normalized. Save the snapshot without permitting overwrite and
queue development disputes. Identical re-import is idempotent.

**Dependencies:** strict report schema, provenance validation and adapter-call metadata.

**Success test:** reordered valid rows import; missing, duplicate or altered labels,
metadata, aggregates and run identities fail; imports cannot overwrite an existing
snapshot. Six import-focused tests plus the CI round trip pass.

**Risk/tradeoff:** a valid schema does not establish trustworthy upstream labels or
verified execution. The local database stores raw text and reports. Execution timing is
mutable wrapper metadata so the same evidence can be moved across machines; this means it
cannot authenticate runtime claims.

## Refined priorities — planned

| Priority | Problem and behavior | Dependencies | Success test | Risks/tradeoffs |
| --- | --- | --- | --- | --- |
| P1 | Synthetic queue utility is not external evidence; run a blinded fresh-pool study with repeated random allocations. | Independent reviewers and review-time capture | Predeclared gain with uncertainty and no untouched-holdout loss. | Selective review can bias conclusions. |
| P2 | Reviewer counts can conceal sparse or divergent raters; show overlap-aware reliability. | Sufficient shared assignments | Contradictory rater visible; sparse overlap suppressed. | Disagreement may reflect expertise. |
| P2 | Single probes confound instability and intervention; add symmetric repeated probes with budgets. | Recorded runtime/model versions | Position bias and stochasticity have distinct seeded signatures. | Triples calls and energy use. |

## New P1 — Local artifact manifest: implemented December 8, 2026

**Problem:** a report can name a judge or model while its local adapter and invocation configuration have changed.

**Behavior:** every evaluation embeds a normalized configuration, its SHA-256 digest, the selected adapter filename and a SHA-256 digest of that local source. The immutable run ID covers the manifest. Import recomputes the configuration and installed adapter digest and rejects missing, stale or judge-incompatible manifests.

**Dependencies:** readable local package source and a stable configuration contract. Ollama manifests bind the exact model tag but not downloaded model weights.

**Success test:** unchanged reports import; configuration mutation, adapter-digest mutation, missing manifests and a recomputed manifest for the wrong judge all fail. The Ollama manifest records its exact model tag and adapter. Six focused tests plus the existing evaluate-to-import CI round trip cover the workflow.

**Risk/tradeoff:** source hashing is conservative—any adapter edit invalidates older reports. Digests do not prove execution, authenticate a machine or establish scorer validity. An actor able to modify code and regenerate the whole report can create a new internally consistent identity.

## New P2 — Reviewer reliability panel: planned

**Problem:** a growing vote count can hide one consistently divergent reviewer.

**Behavior:** show pairwise agreement and coverage for pseudonymous reviewers on overlapping assignments, withholding identities in exports.

**Dependencies:** enough overlapping independently labeled pairs and explicit missing-data handling.

**Success test:** sparse overlap is marked insufficient; a seeded contradictory rater is visible without changing reference labels.

**Risk/tradeoff:** disagreement may represent valid expertise, not poor quality. Do not rank staff or remove a reviewer automatically. Medium effort.

## New P2 — Symmetric and repeated probes: planned

**Problem:** padding only answer A and making one model call confounds style preference with model variability.

**Behavior:** pad both identities in separate runs, repeat original judgments, and report within-configuration instability beside intervention deltas.

**Dependencies:** probe schema, budget caps and recorded model/runtime versions.

**Success test:** a position-biased test judge and a stochastic test judge produce different failure signatures; fixed budgets are enforced.

**Risk/tradeoff:** more calls increase time and energy cost. Start on a small frozen subset, stop when instability prevents interpretation. Medium effort.

## New P3 — Family provenance audit: planned

**Problem:** a team suspects self-family preference but lacks balanced evidence.

**Behavior:** stratify by documented judge/answer families only when labels, tasks and sample coverage are comparable.

**Dependencies:** actual model provenance, balanced examples and a credible held-out labeling procedure.

**Success test:** unknown families stay unknown; imbalanced samples cannot produce a headline bias conclusion.

**Risk/tradeoff:** family names are not causal controls and models may have seen benchmark pairs. Defer until real-run ingestion and provenance checks work. Large validation effort.

