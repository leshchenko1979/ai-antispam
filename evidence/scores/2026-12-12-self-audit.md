# Operational Process Self-Audit — 2026-12-12

> **Verdict:** `DEGRADED` · Process 3 (Internal Self-Audit)

> **Interpreter:** sys.version `3.14.6` · sys.executable `/usr/bin/python3.14` · realpath `/usr/bin/python3.14` · GATE_PYTHON `/usr/bin/python3.14`

> **Ledger read at:** `2026-12-12T23:05:06Z` (701 events) — this artifact describes the ledger AS OF THAT INSTANT, before this run's own row was appended. It is a START-OF-RUN SNAPSHOT, not the ledger's state when you read it: the run row this audit writes lands after the read, and concurrent lanes append throughout the gate window (#142, ruling n=919).

---

## 1. Process Health & Delivery Telemetry

| Metric | Value | Reference / Derivation |
|---|---|---|
| **Total Ledger Events** | `701` | Continuous ledger sequence |
| **Closed Tasks** | `110` | Distinct closed subjects; `116` close rows (6 re-close of a re-opened subject) |
| **First-Pass Yield** | `72.1%` | 49 accepted runs ÷ 68 runs stating an outcome (coverage: 68 of 256 run rows) |
| **Rework Entries** | `11` | Defect count recorded in rework.md |
| **Rework Declarations** | `65/116` (56.0%) | Close rows declaring a `rework=#N` or `rework=none` disposition — canonical trailer read by position: rework=#N 2; rework=none 63; undeclared 51 (printed, never gated — n=386 clause 5) |
| **Rework Share** | `9.1%` | 11 rework entries ÷ (110 closed subjects + 11 rework entries) |
| **Rework per Close** | `10.0%` | 11 rework entries ÷ 110 closed subjects |
| **Change Fail Rate** | `6.4%` | 7 closes that produced a rework entry ÷ 110 closed work units — **linkage coverage `11/11`** entries carry a determinate Subject (100.0%); read the rate only against this coverage |
| **Avg Task Lead Time** | `269202.9s` | Mean intake→close duration over 113 sampled subjects |
| **Total Inference Cost** | `$10040.6855` | Tracked cost across ledger task telemetry — summed from each row's canonical TRAILER only, by position and across every event (issue #90) |
| **Telemetry Outside the Trailer** | `11` row(s) | excluded from the totals above BY DESIGN: these rows carry a telemetry-shaped token outside the canonical trailer — n=141 (claim), n=239 (run), n=365 (run), n=415 (run), n=418 (run), n=419 (run), n=421 (run), n=424 (run), n=425 (run), n=451 (run), n=460 (run). Read each as prose, not as spend |
| **Avg Cost / Closed Task** | `$91.2790` | $10040.6855 total cost ÷ 110 distinct closed subjects |
| **Cost / Successful Task** | `n/a` | $10040.6855 total cost ÷ 0 accepted closed subjects (coverage: 0 of 116 close rows state an outcome) |
| **Total Tokens (In/Out)** | `1016305611 / 29723072020` | Cumulative prompt and completion tokens |
| **Cadence Status** | `DROPPED ROW` | Last run: 47.8h ago · record read: evidence/ledger.jsonl run/score rows whose subject matches is_self_audit_subject (internal-self-audit, or daily self-audit YYYY-MM-DD) · matched 83 · rejected 1 (self-audit-class@2026-11-20) · latest artifact: 2026-12-11 |

---

## 2. Mechanical Gate Verification

| Gate / Command | Outcome | Duration | Notes |
|---|---|---|---|
| `/usr/bin/python3.14 tools/ledger.py verify` | `PASS` | `0.55s` | renumber-paired claim: n=148 #74 — closed by a row filed under #107, the number this item carries since the declared board renumber; the pai |
| `/usr/bin/python3.14 tests/test_ontology.py` | `PASS` | `1.22s` | vocabulary clean: 13 canonical term(s), 2 banned term(s), 137 file(s) scanned |
| `/usr/bin/python3.14 tests/test_rework.py` | `PASS` | `0.09s` | rework gate passed |
| `/usr/bin/python3.14 tests/test_rework_relative_revision.py` | `PASS` | `0.2s` | rework relative-revision gate passed |
| `/usr/bin/python3.14 tests/test_rework_declared_landed.py` | `PASS` | `0.26s` | rework declared-to-landed gate passed — 2 declaration(s) in scope, all resolved to a landed entry |
| `/usr/bin/python3.14 tests/test_single_writer.py` | `PASS` | `0.09s` | single-writer state clean: 8 declared surface(s) audited, locking verified |
| `/usr/bin/python3.14 tests/test_ledger_schema.py` | `PASS` | `0.69s` | ledger schema clean, 4 excused: 701 row(s) audited, all domain invariants & schemas verified |
| `/usr/bin/python3.14 tools/hygiene.py --clean --namespace ai-antispam` | `PASS` | `16.64s` | hygiene cleanup complete: 0 scratch item(s) reaped |
| `/usr/bin/python3.14 tools/hygiene.py --audit --namespace ai-antispam` | `FAIL` | `0.34s` | hygiene evidence supersession: 1 dated artifact(s) over 1 family(ies) — 0 superseded by the naming convention, 0 prose-only (unmarked), 0 ma |
| `/usr/bin/python3.14 tools/roadmap.py --audit` | `PASS` | `0.14s` | Product & cadence roadmap clean: 3 canonical products healthy and cadenced |
| `/usr/bin/python3.14 tests/test_audit_yield.py` | `PASS` | `8.13s` | yield-artifact guard clean: one rounding site, row == scorecard at 14/17 |
| `/usr/bin/python3.14 tests/test_audit_pytest_batch.py` | `PASS` | `9.43s` | pytest-batch driver guard clean: 7 check(s) -- per-file verdicts survive a failure, the knob is off by default, a missing record is UNKNOWN |
| `/usr/bin/python3.14 tests/test_audit_gate_note.py` | `PASS` | `0.47s` | gate-note guard clean: a FAIL note carries its population, PASS keeps its summary |
| `/usr/bin/python3.14 tests/test_close_board_recorded.py` | `PASS` | `0.14s` | close-board gate: excused — 9 row(s) (2 admitted, 7 pre-invariant); this is a visible debt, not a clean run |
| `/usr/bin/python3.14 tests/test_kit_pin.py` | `PASS` | `1.49s` | kit pin passed |
| `/usr/bin/python3.14 -m pytest tests/test_cron_thinness.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.56s` | 16 passed in 0.27s |
| `/usr/bin/python3.14 tests/test_patrol_host_state.py` | `PASS` | `3.89s` | patrol-runner gate passed: 109 check(s) |
| `/usr/bin/python3.14 tests/test_ledger.py` | `PASS` | `148.84s` | ledger gate passed |
| `/usr/bin/python3.14 tests/test_audit_stamp_duration.py` | `PASS` | `9.13s` | audit-stamp duration guard clean: the stamp site carries no literal, and the row tracks the gate work it describes |
| `/usr/bin/python3.14 tests/test_audit_cadence_record.py` | `PASS` | `0.53s` | and the printed record describes the subject PREDICATE (#159) |
| `/usr/bin/python3.14 tests/test_audit_cadence_subject.py` | `PASS` | `0.2s` | variant spelling (#159) recognised, `self-audit-class` rejected, hole still bites |
| `/usr/bin/python3.14 tests/test_audit_cadence_artifact_crosscheck.py` | `FAIL` | `0.15s` | FAIL: 1 problem(s) — - 2026-12-11: artifact `evidence/scores/2026-12-11-self-audit.md` exists and the ledger carries NO self-audit run/score |
| `/usr/bin/python3.14 tests/test_ledger_commit_cites_no_rows.py` | `PASS` | `22.73s` | ledger clause: excused — 3 exempted violation(s) in cd2a3f874a39aacd0073b88372c15e23a4cbc3cd..HEAD; this is a visible debt, not a clean run |
| `/usr/bin/python3.14 tests/test_audit_cadence_own_run.py` | `PASS` | `0.22s` | PASS: own-run excluded, prior hole still named, parameter present and passed |
| `/usr/bin/python3.14 -m pytest tests/test_audit_interpreter_binding.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `10.18s` | 6 passed in 1.48s |
| `/usr/bin/python3.14 -m pytest tests/test_audit_requires_python_preflight.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.61s` | 6 passed in 0.36s |
| `/usr/bin/python3.14 -m pytest tests/test_audit_env_classification.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `4.05s` | 8 passed in 3.05s |
| `/usr/bin/python3.14 tests/test_audit_tree_condition.py` | `PASS` | `0.95s` | audit tree condition: passed |
| `/usr/bin/python3.14 tests/test_board_intake_recorded.py` | `PASS` | `0.18s` | board-intake gate passed: 15 check(s) |
| `/usr/bin/python3.14 tests/test_brain_metrics.py` | `PASS` | `0.32s` | brain-metrics gate passed (6 probe(s), 0 failure(s)) |
| `/usr/bin/python3.14 tests/test_close_row_revision.py` | `PASS` | `1.71s` | close-row revision gate: clean — 93 post-boundary close row(s) declared a revision IN THE CANONICAL RUN and every one RESOLVES; 1 retired by |
| `/usr/bin/python3.14 tests/test_commit_close_keyword.py` | `PASS` | `0.09s` | close-keyword gate: clean — 9 closing spellings refused, 9 lawful subjects accepted, body surface covered, bite proof intact |
| `/usr/bin/python3.14 tests/test_commit_pair_hook.py` | `PASS` | `0.17s` | commit pair hook ok: tools/hooks/pre-commit shipped, executable, wired via core.hooksPath |
| `/usr/bin/python3.14 tests/test_commit_session_trailer.py` | `PASS` | `0.6s` | commit session trailer passed |
| `/usr/bin/python3.14 tests/test_criteria_count.py` | `PASS` | `0.15s` | criteria count: clean — 0 claim(s) over 46 file(s) all read 19 criteria / 6 families (source: the shipped pin v0.5 — no local rubric in this |
| `/usr/bin/python3.14 tests/test_docs_sync.py` | `PASS` | `0.08s` | no TEMPLATE/docs tree — nothing to pair |
| `/usr/bin/python3.14 tests/test_duplicate_prose.py` | `PASS` | `0.09s` | duplicate-prose gate ok: 0 law surface(s), 0 prose block(s), no duplicates |
| `/usr/bin/python3.14 tests/test_gate_fixtures_closure.py` | `PASS` | `5.9s` | gate-fixture closure gate passed |
| `/usr/bin/python3.14 tests/test_gate_invocation_mode.py` | `PASS` | `0.43s` | SKIP no registry/gates.json in this tree — the invocation-mode declaration has not been adopted here, so there is nothing to assert against. |
| `/usr/bin/python3.14 tests/test_gate_registration.py` | `PASS` | `4.05s` | gate registry passed |
| `/usr/bin/python3.14 tests/test_ledger_identity.py` | `PASS` | `1.02s` | ledger identity: SKIPPED — this tree carries a lane resolver and a manifest, but its Worker lane does not resolve to a live session, so no s |
| `/usr/bin/python3.14 tests/test_ledger_index.py` | `PASS` | `0.81s` | ledger index gate clean |
| `/usr/bin/python3.14 tests/test_ledger_no_shrink.py` | `PASS` | `6.48s` | ledger no-shrink: clean — no commit removes a row identity |
| `/usr/bin/python3.14 tests/test_publish.py` | `PASS` | `3.62s` | PASS an in-sync round renders as in-sync |
| `/usr/bin/python3.14 tests/test_questions.py` | `PASS` | `3.74s` | the questions selftest passed: 520 check(s) examined (cached) |
| `/usr/bin/python3.14 tests/test_registry.py` | `PASS` | `0.21s` | SKIPPED — no docs/factory-registry.md, registry/index.json in this tree, so there is no registry to judge. Both are FACTORY DATA generated f |
| `/usr/bin/python3.14 tests/test_roadmap_transition.py` | `PASS` | `1.21s` | roadmap transition: clean — fresh/empty/malformed/incomplete all RED, filled declaration GREEN, skeleton-copy not GREEN; this tree: declared |
| `/usr/bin/python3.14 tests/test_skill_version_contract.py` | `PASS` | `0.14s` | skill-version contract: SKIP — no tracked law file matches skills/*/SKILL.md, TEMPLATE/SKILL.md.tmpl — nothing to judge |
| `/usr/bin/python3.14 tests/test_subject_anchor.py` | `PASS` | `0.2s` | subject-anchor gate passed (11 probe(s), 0 failure(s)); the live fleet reading above is REPORTED, never judged. |
| `/usr/bin/python3.14 tests/test_template_integrity.py` | `PASS` | `0.11s` | no TEMPLATE/ tree — the factory is the instantiation, nothing to classify |
| `/usr/bin/python3.14 -m pytest tests/test_binding_mechanism_exists.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `4.95s` | 3 passed in 3.75s |
| `/usr/bin/python3.14 -m pytest tests/test_close_telemetry_provenance.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `9.66s` | 18 passed in 0.18s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_inflight.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `4.41s` | 7 passed in 3.18s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_namespace.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `6.64s` | 14 passed in 5.32s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_build_residue.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.73s` | 9 passed in 0.66s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_declaration_sweep.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `2.13s` | 13 passed in 0.95s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_stale_dirs.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.67s` | 14 passed in 0.69s |
| `/usr/bin/python3.14 -m pytest tests/test_hygiene_branch_occupancy.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.43s` | 9 passed in 0.24s |
| `/usr/bin/python3.14 -m pytest tests/test_insights_gate_recorded.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.55s` | 24 passed, 1 skipped in 0.28s |
| `/usr/bin/python3.14 -m pytest tests/test_ledger_close_preflight.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `4.13s` | 7 passed in 2.91s |
| `/usr/bin/python3.14 -m pytest tests/test_ledger_event_authorized.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.47s` | 4 passed in 0.27s |
| `/usr/bin/python3.14 -m pytest tests/test_registry_attest.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.44s` | 9 passed in 0.24s |
| `/usr/bin/python3.14 -m pytest tests/test_registry_render.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.51s` | 29 passed in 0.29s |
| `/usr/bin/python3.14 -m pytest tests/test_score_gate_recorded.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `1.76s` | 24 passed, 1 skipped in 0.64s |
| `/usr/bin/python3.14 -m pytest tests/test_self_audit_push_gate.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `3.07s` | 5 passed in 1.92s |
| `/usr/bin/python3.14 -m pytest tests/test_audit_rates.py -q -p no:logfire -p no:pytest_logfire` | `PASS` | `6.8s` | 19 passed in 5.61s |

### 2.1 Failing gate output (full)

**`/usr/bin/python3.14 tools/hygiene.py --audit --namespace ai-antispam`** -- FAIL, rc=1, 0.34s

```
hygiene namespace: ai-antispam (default, the repository directory name)
hygiene declaration: 0 path(s) declared live, 0 declared scratch (docs/hygiene-protected.json)
hygiene build residue: 28 item(s) over 3 worktree(s) — __pycache__ 23, .pytest_cache 3, .ruff_cache 2 (declared out, q15; removes: no)
hygiene declaration sweep: 32 family(ies) over 12 live file(s) — 11 target(s), 0 unmatched (removes: no)
  audit-rates-exemptions               absent (no live file)
  cadence-crosscheck-exemptions        8 target(s), 0 unmatched
  close-board-exemptions               absent (no live file)
  commit-subject-issue-refs            absent (no live file)
  criterion-path-exemptions            absent (no live file)
  duty-receipt-exemptions              absent (no live file)
  harness-bindings                     absent (no live file)
  hygiene-protected                    absent (no live file)
  landing-route-debt                   absent (no live file)
  law-uuid-exemptions                  absent (no live file)
  ledger-authorizations                not swept — entries name LANES (actors and by_event values), not a path or a commit
  ledger-commit-exemptions             3 target(s), 0 unmatched
  ledger-citation-exemptions           absent (no live file)
  ledger-close-board-exemptions        not swept — entries are keyed by ledger ROW IDENTITY (`n` + `ts`) and the ledger is append-only, so no entry here can be stranded by a rename; the close-board gate reconciles every entry against a LIVE read of the ledger's own rows
  ledger-exemptions                    not swept — entries name a BOARD ISSUE (`subject`), which this leg cannot read offline
  ledger-invariants                    not swept — entries are dates and ledger row numbers, neither of which a rename can strand
  ledger-no-shrink-exemptions          absent (no live file)
  ledger-ref-roles-exemptions          absent (no live file)
  ledger-subject-form-exemptions       absent (no live file)
  ledger-refs-kinds                    not swept — entries are ledger VOCABULARY names (kinds and events), not a target object
  ledger-renumbers                     not swept — entries are DECLARED subject renumbers (an old board number and its successor); the ledger gate reconciles them against the board, and neither half is a tree path a rename could strand
  ledger-repos                         not swept — entries are SIBLING REPOSITORY labels keyed to a checkout path OUTSIDE this tree (`repos` is a name -> path object, so a `field` probe would return its KEYS -- the labels -- rather than a target). The path a label names is by definition not in this tree, so a `path` probe would report every correct entry as a stale debt, the false positive inverted; the label is reconciled by the close-row revision gate and the write path, which both refuse a label this map does not carry
  ledger-retirements                   not swept — entries name LEDGER ROWS, and the ledger is append-only -- a row cannot be stranded
  ledger-schema-exemptions             not swept — entries are keyed by ledger row `n`; the same append-only reason as above
  mechanism-splits                     absent (no live file)
  ontology-exemptions                  absent (no live file)
  products                             not swept — entries are product records, whose `id` is an internal label and not a tree object
  rework-relative-revision-exemptions  absent (no live file)
  ruling-board-exemptions              absent (no live file)
  shipped-audit-skips                  absent (no live file)
  shipped-mechanism-law                absent (no live file)
  skill-version-exemptions             absent (no live file)
hygiene placement: 274 file(s) over 11 declared directory(ies) — 2 mismatch(es), 0 naming mismatch(es), 0 git-ignored (excluded) (removes: no)
  registry                   5 file(s), json
  registry/factories         1 file(s), json
  skills/meta-factory      absent (no such directory)
  tests                     98 file(s), python
  docs                      40 file(s), markdown|json
  docs/instruments           6 file(s), markdown
  docs/methodology           5 file(s), markdown
  docs/projects            absent (no such directory)
  docs/proposals           absent (no such directory)
  docs/stories             absent (no such directory)
  docs/subject               2 file(s), markdown
  evidence                  12 file(s), markdown|jsonl
  evidence/scores           79 file(s), markdown
  evidence/deliverables    absent (no such directory)
  evidence/reviews         absent (no such directory)
  TEMPLATE                 absent (no such directory)
  roles                    absent (no such directory)
  tools                     24 file(s), python|shell|javascript|text|json
  tools/box                absent (no such directory)
  tools/hooks                2 file(s), text
  reviews                  unmapped — a container of per-review subdirectories; no file sits directly under it
  UNDECLARED certs — a directory this tree carries that neither PLACEMENT_MAP nor PLACEMENT_UNMAPPED names, so nothing checks its contents
  UNDECLARED grafana — a directory this tree carries that neither PLACEMENT_MAP nor PLACEMENT_UNMAPPED names, so nothing checks its contents
  UNDECLARED landing_page — a directory this tree carries that neither PLACEMENT_MAP nor PLACEMENT_UNMAPPED names, so nothing checks its contents
  UNDECLARED scripts — a directory this tree carries that neither PLACEMENT_MAP nor PLACEMENT_UNMAPPED names, so nothing checks its contents
  UNDECLARED spikes — a directory this tree carries that neither PLACEMENT_MAP nor PLACEMENT_UNMAPPED names, so nothing checks its contents
  UNDECLARED src — a directory this tree carries that neither PLACEMENT_MAP nor PLACEMENT_UNMAPPED names, so nothing checks its contents
  MISMATCH tests/linked_channel_test.csv — unknown:.csv, and `tests` declares python (a gate is a program; the fixtures it plants live in subdirectories)
  MISMATCH evidence/.ledger.lock — unknown:.lock, and `evidence` declares markdown|jsonl (a dated record, plus the append-only ledger)
hygiene stale directories: 3 tree(s), 3 outside the namespace `/tmp/ai-antispam-*`, 0 prunable, 3 landed, 3 older than 24h (removes: no)
hygiene branch occupancy: 3 tree(s) on 3 branch(es), 0 branch(es) multiply held (removes: no)
hygiene evidence supersession: 1 dated artifact(s) over 1 family(ies) — 0 superseded by the naming convention, 0 prose-only (unmarked), 0 marked (removes: no)
```

**`/usr/bin/python3.14 tests/test_audit_cadence_artifact_crosscheck.py`** -- FAIL, rc=1, 0.15s

```
Gate: every scorecard artifact date carries a self-audit run row (#159)
  record: evidence/ledger.jsonl run/score rows whose subject matches is_self_audit_subject
  exempt: /root/ai-antispam/docs/cadence-crosscheck-exemptions.json (dated entries, printed on every run)
  excused: 2026-09-28 -- The 2026-09-28 audit ran and its scorecard was committed (`evidence: re-render 2026-09-28 scorecard`, 3dbe793)
  excused: 2026-10-03 -- The #116 measured incident, in that defect's own words: the artifact `dd16280` was committed, the owed `run` r
  excused: 2026-10-25 -- The #124 window. The 2026-10-25 audit ran and its artifact was committed (`evidence: daily self-audit 2026-10-
  excused: 2026-10-26 -- The #124 window's second dropped handoff: the 2026-10-26 artifact was committed (`evidence: daily self-audit 2
  examined 79 artifact date(s), 74 with a self-audit run row, 5 without (4 excused)
FAIL: 1 problem(s)
  - 2026-12-11: artifact `evidence/scores/2026-12-11-self-audit.md` exists and the ledger carries NO self-audit run/score row dated 2026-12-11 -- the handoff was dropped
```


---

## 3. Calibration Spot-Check (Sampled Task)

- **Sampled Subject:** `#171`
- **Intake Recorded:** `YES`
- **Claim Lock Recorded:** `YES`
- **Close Verified:** `YES`
- **Sequence Integrity:** `VERIFIED`
