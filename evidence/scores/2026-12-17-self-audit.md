# Operational Process Self-Audit — 2026-12-17

> **Verdict:** `DEGRADED` · Process 3 (Internal Self-Audit)

> **Interpreter:** sys.version `3.14.6` · sys.executable `/usr/bin/python3.14` · realpath `/usr/bin/python3.14` · GATE_PYTHON `/usr/bin/python3.14`

> **Ledger read at:** `2026-12-17T23:04:25Z` (727 events) — this artifact describes the ledger AS OF THAT INSTANT, before this run's own row was appended. It is a START-OF-RUN SNAPSHOT, not the ledger's state when you read it: the run row this audit writes lands after the read, and concurrent lanes append throughout the gate window (#142, ruling n=919).

---

## 1. Process Health & Delivery Telemetry

| Metric | Value | Reference / Derivation |
|---|---|---|
| **Total Ledger Events** | `727` | Continuous ledger sequence |
| **Closed Tasks** | `113` | Distinct closed subjects; `119` close rows (6 re-close of a re-opened subject) |
| **First-Pass Yield** | `73.6%` | 53 accepted runs ÷ 72 runs stating an outcome (coverage: 72 of 273 run rows) |
| **Rework Entries** | `11` | Defect count recorded in rework.md |
| **Rework Declarations** | `68/119` (57.1%) | Close rows declaring a `rework=#N` or `rework=none` disposition — canonical trailer read by position: rework=#N 2; rework=none 66; undeclared 51 (printed, never gated — n=386 clause 5) |
| **Rework Share** | `8.9%` | 11 rework entries ÷ (113 closed subjects + 11 rework entries) |
| **Rework per Close** | `9.7%` | 11 rework entries ÷ 113 closed subjects |
| **Change Fail Rate** | `6.2%` | 7 closes that produced a rework entry ÷ 113 closed work units — **linkage coverage `11/11`** entries carry a determinate Subject (100.0%); read the rate only against this coverage |
| **Avg Task Lead Time** | `263748.3s` | Mean intake→close duration over 116 sampled subjects |
| **Total Inference Cost** | `$10057.9727` | Tracked cost across ledger task telemetry — summed from each row's canonical TRAILER only, by position and across every event (issue #90) |
| **Telemetry Outside the Trailer** | `12` row(s) | excluded from the totals above BY DESIGN: these rows carry a telemetry-shaped token outside the canonical trailer — n=141 (claim), n=239 (run), n=365 (run), n=415 (run), n=418 (run), n=419 (run), n=421 (run), n=424 (run), n=425 (run), n=451 (run), n=460 (run), n=704 (run). Read each as prose, not as spend |
| **Avg Cost / Closed Task** | `$89.0086` | $10057.9727 total cost ÷ 113 distinct closed subjects |
| **Cost / Successful Task** | `n/a` | $10057.9727 total cost ÷ 0 accepted closed subjects (coverage: 0 of 119 close rows state an outcome) |
| **Total Tokens (In/Out)** | `1019370009 / 29762067227` | Cumulative prompt and completion tokens |
| **Cadence Status** | `MISSED (run) · excused 2026-12-11 (admitted, empty repair space)` | Last run: 71.9h ago · record read: evidence/ledger.jsonl run/score rows whose subject matches is_self_audit_subject (internal-self-audit, or daily self-audit YYYY-MM-DD) · matched 86 · rejected 1 (self-audit-class@2026-11-20) · latest artifact: 2026-12-14 |

---

## 2. Mechanical Gate Verification

| Gate / Command | Outcome | Duration | Notes |
|---|---|---|---|
| `/usr/bin/python3.14 tools/ledger.py verify` | `PASS` | `4.87s` | renumber-paired claim: n=148 #74 — closed by a row filed under #107, the number this item carries since the declared board renumber; the pai |
| `/usr/bin/python3.14 tests/test_ontology.py` | `UNKNOWN` | `>=30.09s` | budget exhausted: the gate was killed at 30.00s after running 30.09s, and killed AGAIN on the one bounded retry (first attempt 31.9s) -- UNK |
| `/usr/bin/python3.14 tests/test_rework.py` | `PASS` | `0.69s` | rework gate passed |
| `/usr/bin/python3.14 tests/test_rework_relative_revision.py` | `PASS` | `12.89s` | rework relative-revision gate passed |
| `/usr/bin/python3.14 tests/test_rework_declared_landed.py` | `PASS` | `22.83s` | rework declared-to-landed gate passed — 2 declaration(s) in scope, all resolved to a landed entry |
| `/usr/bin/python3.14 tests/test_single_writer.py` | `PASS` | `1.05s` | single-writer state clean: 8 declared surface(s) audited, locking verified |
| `/usr/bin/python3.14 tests/test_ledger_schema.py` | `PASS` | `6.52s` | ledger schema clean, 4 excused: 727 row(s) audited, all domain invariants & schemas verified |
| `/usr/bin/python3.14 tools/hygiene.py --clean --namespace ai-antispam` | `UNKNOWN` | `>=30.1s` | budget exhausted: the gate was killed at 30.00s after running 30.10s, and killed AGAIN on the one bounded retry (first attempt 30.04s) -- UN |
| `/usr/bin/python3.14 tools/hygiene.py --audit --namespace ai-antispam` | `UNKNOWN` | `>=30.06s` | budget exhausted: the gate was killed at 30.00s after running 30.06s, and killed AGAIN on the one bounded retry (first attempt 30.01s) -- UN |
| `/usr/bin/python3.14 tools/roadmap.py --audit` | `PASS` | `20.67s` | Product & cadence roadmap clean: 3 canonical products healthy and cadenced |
| `/usr/bin/python3.14 tests/test_audit_yield.py` | `UNKNOWN` | `>=30.46s` | budget exhausted: the gate was killed at 30.00s after running 30.46s, and killed AGAIN on the one bounded retry (first attempt 30.01s) -- UN |
| `/usr/bin/python3.14 tests/test_audit_pytest_batch.py` | `UNKNOWN` | `>=30.11s` | budget exhausted: the gate was killed at 30.00s after running 30.11s, and killed AGAIN on the one bounded retry (first attempt 30.09s) -- UN |
| `/usr/bin/python3.14 tests/test_audit_gate_note.py` | `PASS` | `0.58s` | gate-note guard clean: a FAIL note carries its population, PASS keeps its summary |
| `/usr/bin/python3.14 tests/test_close_board_recorded.py` | `PASS` | `0.24s` | close-board gate: excused — 9 row(s) (2 admitted, 7 pre-invariant); this is a visible debt, not a clean run |
| `/usr/bin/python3.14 tests/test_kit_pin.py` | `PASS` | `8.52s` | kit pin passed |
| `/usr/bin/python3.14 -m pytest tests/test_cron_thinness.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `16.18s` | 16 passed in 0.90s |
| `/usr/bin/python3.14 tests/test_patrol_host_state.py` | `PASS` | `25.51s` | patrol-runner gate passed: 109 check(s) |
| `/usr/bin/python3.14 tests/test_ledger.py` | `UNKNOWN` | `>=350.09s` | budget exhausted: the gate was killed at 350.00s after running 350.09s, and killed AGAIN on the one bounded retry (first attempt 350.09s) -- |
| `/usr/bin/python3.14 tests/test_audit_stamp_duration.py` | `PASS` | `13.27s` | audit-stamp duration guard clean: the stamp site carries no literal, and the row tracks the gate work it describes |
| `/usr/bin/python3.14 tests/test_audit_cadence_record.py` | `PASS` | `1.86s` | and the printed record describes the subject PREDICATE (#159) |
| `/usr/bin/python3.14 tests/test_audit_cadence_subject.py` | `PASS` | `1.83s` | variant spelling (#159) recognised, `self-audit-class` rejected, hole still bites |
| `/usr/bin/python3.14 tests/test_audit_cadence_artifact_crosscheck.py` | `PASS` | `1.43s` | PASS: every artifact date carries a self-audit run row, or a dated exemption |
| `/usr/bin/python3.14 tests/test_cadence_exemption_leg.py` | `PASS` | `0.69s` | PASS: admitted holes are excused but visible, unadmitted holes still red, staleness never excused |
| `/usr/bin/python3.14 tests/test_ledger_commit_cites_no_rows.py` | `UNKNOWN` | `>=38.38s` | budget exhausted: the gate was killed at 35.00s after running 38.38s, and killed AGAIN on the one bounded retry (first attempt 35.05s) -- UN |
| `/usr/bin/python3.14 tests/test_audit_cadence_own_run.py` | `PASS` | `8.5s` | PASS: own-run excluded, prior hole still named, parameter present and passed |
| `/usr/bin/python3.14 -m pytest tests/test_audit_interpreter_binding.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `140.96s` | 6 passed in 2.65s |
| `/usr/bin/python3.14 -m pytest tests/test_audit_requires_python_preflight.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `4.24s` | 6 passed in 2.67s |
| `/usr/bin/python3.14 -m pytest tests/test_audit_env_classification.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `5.99s` | 8 passed in 4.77s |
| `/usr/bin/python3.14 tests/test_audit_tree_condition.py` | `PASS` | `1.19s` | audit tree condition: passed |
| `/usr/bin/python3.14 tests/test_board_intake_recorded.py` | `PASS` | `0.27s` | board-intake gate passed: 15 check(s) |
| `/usr/bin/python3.14 tests/test_brain_metrics.py` | `PASS` | `0.84s` | brain-metrics gate passed (6 probe(s), 0 failure(s)) |
| `/usr/bin/python3.14 tests/test_close_row_revision.py` | `PASS` | `13.07s` | close-row revision gate: clean — 96 post-boundary close row(s) declared a revision IN THE CANONICAL RUN and every one RESOLVES; 1 retired by |
| `/usr/bin/python3.14 tests/test_commit_close_keyword.py` | `PASS` | `0.13s` | close-keyword gate: clean — 9 closing spellings refused, 9 lawful subjects accepted, body surface covered, bite proof intact |
| `/usr/bin/python3.14 tests/test_commit_pair_hook.py` | `PASS` | `0.33s` | commit pair hook ok: tools/hooks/pre-commit shipped, executable, wired via core.hooksPath |
| `/usr/bin/python3.14 tests/test_commit_session_trailer.py` | `PASS` | `0.7s` | commit session trailer passed |
| `/usr/bin/python3.14 tests/test_criteria_count.py` | `PASS` | `0.83s` | criteria count: clean — 0 claim(s) over 46 file(s) all read 19 criteria / 6 families (source: the shipped pin v0.5 — no local rubric in this |
| `/usr/bin/python3.14 tests/test_docs_sync.py` | `PASS` | `0.16s` | no TEMPLATE/docs tree — nothing to pair |
| `/usr/bin/python3.14 tests/test_duplicate_prose.py` | `PASS` | `0.11s` | duplicate-prose gate ok: 0 law surface(s), 0 prose block(s), no duplicates |
| `/usr/bin/python3.14 tests/test_gate_fixtures_closure.py` | `PASS` | `9.33s` | gate-fixture closure gate passed |
| `/usr/bin/python3.14 tests/test_gate_invocation_mode.py` | `PASS` | `0.5s` | SKIP no registry/gates.json in this tree — the invocation-mode declaration has not been adopted here, so there is nothing to assert against. |
| `/usr/bin/python3.14 tests/test_gate_registration.py` | `PASS` | `12.04s` | gate registry passed |
| `/usr/bin/python3.14 tests/test_ledger_identity.py` | `PASS` | `1.37s` | ledger identity: SKIPPED — this tree carries a lane resolver and a manifest, but its Worker lane does not resolve to a live session, so no s |
| `/usr/bin/python3.14 tests/test_ledger_index.py` | `PASS` | `1.32s` | ledger index gate clean |
| `/usr/bin/python3.14 tests/test_ledger_no_shrink.py` | `PASS` | `24.68s` | ledger no-shrink: clean — no commit removes a row identity |
| `/usr/bin/python3.14 tests/test_publish.py` | `PASS` | `6.03s` | PASS an in-sync round renders as in-sync |
| `/usr/bin/python3.14 tests/test_questions.py` | `PASS` | `12.02s` | the questions selftest passed: 520 check(s) examined (cached) |
| `/usr/bin/python3.14 tests/test_registry.py` | `PASS` | `0.28s` | SKIPPED — no docs/factory-registry.md, registry/index.json in this tree, so there is no registry to judge. Both are FACTORY DATA generated f |
| `/usr/bin/python3.14 tests/test_roadmap_transition.py` | `PASS` | `1.46s` | roadmap transition: clean — fresh/empty/malformed/incomplete all RED, filled declaration GREEN, skeleton-copy not GREEN; this tree: declared |
| `/usr/bin/python3.14 tests/test_skill_version_contract.py` | `PASS` | `0.34s` | skill-version contract: SKIP — no tracked law file matches skills/*/SKILL.md, TEMPLATE/SKILL.md.tmpl — nothing to judge |
| `/usr/bin/python3.14 tests/test_subject_anchor.py` | `PASS` | `0.25s` | subject-anchor gate passed (11 probe(s), 0 failure(s)); the live fleet reading above is REPORTED, never judged. |
| `/usr/bin/python3.14 tests/test_template_integrity.py` | `PASS` | `0.1s` | no TEMPLATE/ tree — the factory is the instantiation, nothing to classify |
| `/usr/bin/python3.14 -m pytest tests/test_binding_mechanism_exists.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `19.5s` | 3 passed in 6.18s |
| `/usr/bin/python3.14 -m pytest tests/test_close_telemetry_provenance.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `17.61s` | 18 passed in 0.62s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_inflight.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `4.89s` | 7 passed in 3.69s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_namespace.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `15.44s` | 14 passed in 14.19s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_build_residue.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `2.31s` | 9 passed in 0.91s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_declaration_sweep.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `2.51s` | 13 passed in 1.15s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_stale_dirs.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `2.22s` | 14 passed in 0.87s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_branch_occupancy.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.72s` | 9 passed in 0.43s |
| `/usr/bin/python3.14 -m pytest tests/test_insights_gate_recorded.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.75s` | 24 passed, 1 skipped in 0.32s |
| `/usr/bin/python3.14 -m pytest tests/test_ledger_close_preflight.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `5.59s` | 7 passed in 4.27s |
| `/usr/bin/python3.14 -m pytest tests/test_ledger_event_authorized.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.58s` | 4 passed in 0.26s |
| `/usr/bin/python3.14 -m pytest tests/test_registry_attest.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.47s` | 9 passed in 0.15s |
| `/usr/bin/python3.14 -m pytest tests/test_registry_render.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.76s` | 29 passed in 0.28s |
| `/usr/bin/python3.14 -m pytest tests/test_score_gate_recorded.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.75s` | 24 passed, 1 skipped in 0.38s |
| `/usr/bin/python3.14 -m pytest tests/test_self_audit_push_gate.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `2.59s` | 5 passed in 1.28s |
| `/usr/bin/python3.14 -m pytest tests/test_audit_rates.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `12.95s` | 19 passed in 10.83s |

### 2.1 Failing gate output (full)

**`/usr/bin/python3.14 tests/test_ontology.py`** -- UNKNOWN (no verdict), rc=124, 30.09s

```
budget exhausted: the gate was killed at 30.00s after running 30.09s, and killed AGAIN on the one bounded retry (first attempt 31.9s) -- UNKNOWN, no verdict taken
```

**`/usr/bin/python3.14 tools/hygiene.py --clean --namespace ai-antispam`** -- UNKNOWN (no verdict), rc=124, 30.1s

```
budget exhausted: the gate was killed at 30.00s after running 30.10s, and killed AGAIN on the one bounded retry (first attempt 30.04s) -- UNKNOWN, no verdict taken
```

**`/usr/bin/python3.14 tools/hygiene.py --audit --namespace ai-antispam`** -- UNKNOWN (no verdict), rc=124, 30.06s

```
budget exhausted: the gate was killed at 30.00s after running 30.06s, and killed AGAIN on the one bounded retry (first attempt 30.01s) -- UNKNOWN, no verdict taken
```

**`/usr/bin/python3.14 tests/test_audit_yield.py`** -- UNKNOWN (no verdict), rc=124, 30.46s

```
budget exhausted: the gate was killed at 30.00s after running 30.46s, and killed AGAIN on the one bounded retry (first attempt 30.01s) -- UNKNOWN, no verdict taken
```

**`/usr/bin/python3.14 tests/test_audit_pytest_batch.py`** -- UNKNOWN (no verdict), rc=124, 30.11s

```
budget exhausted: the gate was killed at 30.00s after running 30.11s, and killed AGAIN on the one bounded retry (first attempt 30.09s) -- UNKNOWN, no verdict taken
```

**`/usr/bin/python3.14 tests/test_ledger.py`** -- UNKNOWN (no verdict), rc=124, 350.09s

```
budget exhausted: the gate was killed at 350.00s after running 350.09s, and killed AGAIN on the one bounded retry (first attempt 350.09s) -- UNKNOWN, no verdict taken
```

**`/usr/bin/python3.14 tests/test_ledger_commit_cites_no_rows.py`** -- UNKNOWN (no verdict), rc=124, 38.38s

```
budget exhausted: the gate was killed at 35.00s after running 38.38s, and killed AGAIN on the one bounded retry (first attempt 35.05s) -- UNKNOWN, no verdict taken
```


---

## 3. Calibration Spot-Check (Sampled Task)

- **Sampled Subject:** `#182`
- **Intake Recorded:** `YES`
- **Claim Lock Recorded:** `YES`
- **Close Verified:** `YES`
- **Sequence Integrity:** `VERIFIED`
