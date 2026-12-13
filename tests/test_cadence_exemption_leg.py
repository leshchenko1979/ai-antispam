#!/usr/bin/env python3
"""Gate: the cadence VERDICT leg consumes the same exemption table the crosscheck reads (#181).

WHY THIS FILE EXISTS. `tools/audit.py` had two readers of one fact and they disagreed. The
crosscheck gate (`tests/test_audit_cadence_artifact_crosscheck.py`) reads
`docs/cadence-crosscheck-exemptions.json`, admits a dated hole as visible debt, prints it as
`excused:` and stays green. The cadence verdict leg did not read the table at all:
`find_cadence_holes` took only `(row_dates, artifact_dates, latest_artifact)`, and
`cadence_stats` set `cadence_held = cadence_held and not holes`, so an admitted day still reded
`judge_gates`. Measured on the 2026-12-13 audit: 66 of 66 gates PASS, 0 FAIL, 0 SKIP, and the
verdict was `DEGRADED` purely from `Cadence Status HOLE 2026-12-11` -- a day already admitted
(artifact_commit 1673847) because the ledger is append-only and `append` has no `--ts`, so the
hole is unrepeatable by construction. With `CADENCE_HOLE_LOOKBACK_DAYS = 7` that one admitted
hole reded every daily audit from 2026-12-12 through 2026-12-17 with all gates green, which
also made a GENUINE new cadence failure inside that window indistinguishable from the admitted
one. That is the "permanent red with no repair space" class this factory treats as a defect.

THREE ARMS, because a fix that merely silences the red would be a worse defect than the one it
replaces:

* **arm 1 -- the fix bites.** An artifact day with no row, and an exemption for exactly that
  day: `cadence_held` must be True, and the exempted day must STILL BE NAMED in the rendered
  label (`... excused <date> (admitted, empty repair space)`). The table's own `_note` calls an
  entry "visible debt, not forgiveness", so a mute that stops printing it is a failure here.
* **arm 2 -- it is not a mute.** The same fixture with the exemption REMOVED: `cadence_held`
  must be False and the state must name the hole. Without this arm, excusing everything would
  pass.
* **arm 3 -- staleness is never excused.** A last run more than 30h old, with an exemption for
  the hole: `cadence_held` must still be False. An exemption forgives a missing handoff, never
  a stopped clock.

A fourth leg (`leg_split_bites`) is the in-file bite proof: it neuters the split BOTH ways
(excuse everything, excuse nothing) over the same fixtures and requires the corresponding arm
to fail. A test that passes with and without the fix proves nothing, so the discrimination is
asserted here rather than only reported by hand.

The fixtures are throwaway trees (`<tmp>/evidence/{ledger.jsonl,scores}` plus
`<tmp>/docs/cadence-crosscheck-exemptions.json`), never this factory's live table: the leg
resolves its exemption table from the tree the scores directory sits in, and `--exemptions`
overrides it explicitly. Days are derived from the clock, never pinned -- a hardcoded date
starts lying the moment the calendar moves past it, and it lies in the direction that PASSES
(every artifact outside the 7-day lookback, no holes, HELD for the wrong reason).

Run:  python3 tests/test_cadence_exemption_leg.py [--exemptions PATH]
Exit: 0 all three arms and the bite proof hold, 1 any arm fails.
"""

from __future__ import annotations

import datetime
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import audit  # noqa: E402  (the tool under test; fixture paths keep it off live state)

SELF_AUDIT = "internal-self-audit"
FRESH_HOURS = 1.0
# The leg's threshold is 30h; 40h is unambiguously past it, and always lands on D-2.
STALE_HOURS = 40.0

NOW = datetime.datetime.now(datetime.timezone.utc)
TODAY = NOW.date()
YESTERDAY = (TODAY - datetime.timedelta(days=1)).isoformat()
TWO_DAYS_AGO = (TODAY - datetime.timedelta(days=2)).isoformat()

EXEMPT_REASON = "fixture admission: the run happened, its handoff row never landed"
EXEMPT_REPAIR = "append-only ledger with no --ts: no retro row can carry the stamp"

def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)

FAILURES: list[str] = []

def _row_ts(day: str, now: datetime.datetime, hours_ago: float) -> str:
    """A timestamp ON `day`, clamped into it so a fresh row never teleports onto another day.

    The upper clamp keeps a row on its own day; the lower clamp covers a run at 00:xx UTC,
    where `now - hours` has already fallen back into yesterday. Both matter: a row that moves
    off its day orphans an artifact and manufactures a hole this gate would then blame on the
    code under test (the fixture lesson recorded in tests/test_audit_cadence_own_run.py).
    """
    base = datetime.datetime.fromisoformat(f"{day}T00:00:00+00:00")
    candidate = now - datetime.timedelta(hours=hours_ago)
    return max(base, min(candidate, base.replace(hour=23))).isoformat().replace("+00:00", "Z")

def build_fixture(
    root: Path,
    *,
    artifacts: list[str],
    rows: list[str],
    hours_ago: float,
    exempt: list[str],
) -> tuple[Path, Path, Path]:
    """A throwaway `(ledger, scores, exemptions)` triple with exact artifact/row days.

    `exempt` names the days admitted in the fixture's OWN table, which lives under the same
    temp root the scores directory sits in -- so the default resolution path is exercised and
    this factory's live admissions can never leak into a fixture run.
    """
    ledger = root / "evidence" / "ledger.jsonl"
    scores = root / "evidence" / "scores"
    table = root / "docs" / "cadence-crosscheck-exemptions.json"
    scores.mkdir(parents=True, exist_ok=True)
    table.parent.mkdir(parents=True, exist_ok=True)
    for day in artifacts:
        (scores / f"{day}-self-audit.md").write_text("# fixture scorecard\n", encoding="utf-8")

    now = datetime.datetime.now(datetime.timezone.utc)
    lines = [
        json.dumps(
            {
                "n": i + 1,
                "ts": _row_ts(day, now, hours_ago),
                "event": "run",
                "actor": "hq",
                "subject": SELF_AUDIT,
                "detail": "fixture row",
            }
        )
        for i, day in enumerate(rows)
    ]
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("\n".join(lines) + "\n" if lines else "", encoding="utf-8")

    table.write_text(
        json.dumps(
            {
                "_note": "fixture table for tests/test_cadence_exemption_leg.py",
                "exemptions": [
                    {
                        "date": day,
                        "reason": EXEMPT_REASON,
                        "empty_repair_space": EXEMPT_REPAIR,
                    }
                    for day in exempt
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return ledger, scores, table

def _cadence(ledger: Path, scores: Path, table: Path) -> dict:
    """`check_cadence_integrity(..., exemptions_path=table)` -- the split must be reachable.

    `exemptions_path` is passed EXPLICITLY here, matching the `--exemptions` override the
    crosscheck gate already carries: a fixture must be able to name its own table. A pre-fix
    `audit.py` has no such parameter, and that `TypeError` IS the red this gate exists for.
    """
    return audit.check_cadence_integrity(ledger, scores, exemptions_path=table)

def leg_exemption_holds_and_stays_visible() -> None:
    """Arm 1: the admitted hole stops reding the verdict, and is still printed."""
    with tempfile.TemporaryDirectory() as tmp:
        ledger, scores, table = build_fixture(
            Path(tmp),
            artifacts=[YESTERDAY, TODAY],
            rows=[TODAY],  # fresh clock; YESTERDAY is the hole
            hours_ago=FRESH_HOURS,
            exempt=[YESTERDAY],
        )
        stats = _cadence(ledger, scores, table)

    check(
        "arm 1 — the admitted hole is found",
        stats.get("holes") == [YESTERDAY],
        f"holes={stats.get('holes')!r}",
    )
    check(
        "arm 1 — it is split into the excused population",
        stats.get("holes_excused") == [YESTERDAY] and stats.get("holes_unexcused") == [],
        f"excused={stats.get('holes_excused')!r} unexcused={stats.get('holes_unexcused')!r}",
    )
    check(
        "arm 1 — cadence_held is True (the fix bites)",
        stats.get("cadence_held") is True,
        f"cadence_held={stats.get('cadence_held')!r} state={stats.get('state')!r}",
    )
    check(
        "arm 1 — the state reads 'held', not 'hole'",
        stats.get("state") == "held",
        f"state={stats.get('state')!r}",
    )
    label = audit.render_cadence_label(stats)
    check(
        "arm 1 — the exempted day is STILL NAMED in the label",
        YESTERDAY in label and "excused" in label,
        f"label={label!r}",
    )
    check(
        "arm 1 — the label states the empty repair space",
        "empty repair space" in label,
        f"label={label!r}",
    )

def leg_without_exemption_still_reds() -> None:
    """Arm 2: the SAME fixture with no admission -- not a mute."""
    with tempfile.TemporaryDirectory() as tmp:
        ledger, scores, table = build_fixture(
            Path(tmp),
            artifacts=[YESTERDAY, TODAY],
            rows=[TODAY],
            hours_ago=FRESH_HOURS,
            exempt=[],  # the ONLY difference from arm 1
        )
        stats = _cadence(ledger, scores, table)

    check(
        "arm 2 — the hole is still found",
        stats.get("holes") == [YESTERDAY],
        f"holes={stats.get('holes')!r}",
    )
    check(
        "arm 2 — nothing is excused",
        stats.get("holes_excused") == [] and stats.get("holes_unexcused") == [YESTERDAY],
        f"excused={stats.get('holes_excused')!r} unexcused={stats.get('holes_unexcused')!r}",
    )
    check(
        "arm 2 — cadence_held is False (it is not a mute)",
        stats.get("cadence_held") is False,
        f"cadence_held={stats.get('cadence_held')!r}",
    )
    check(
        "arm 2 — the state names the hole",
        stats.get("state") == "hole",
        f"state={stats.get('state')!r}",
    )
    label = audit.render_cadence_label(stats)
    check(
        "arm 2 — the label names the hole and its day",
        "HOLE" in label and YESTERDAY in label,
        f"label={label!r}",
    )

def leg_staleness_is_never_excused() -> None:
    """Arm 3: a stopped clock is not forgiven by an admission for a hole."""
    with tempfile.TemporaryDirectory() as tmp:
        ledger, scores, table = build_fixture(
            Path(tmp),
            artifacts=[YESTERDAY],
            rows=[TWO_DAYS_AGO],  # 40h old -> stale
            hours_ago=STALE_HOURS,
            exempt=[YESTERDAY],  # the hole IS admitted
        )
        stats = _cadence(ledger, scores, table)

    check(
        "arm 3 — the stale clock is measured past 30h",
        (stats.get("hours_since_last_run") or 0) > 30.0,
        f"hours={stats.get('hours_since_last_run')!r}",
    )
    check(
        "arm 3 — the hole is genuinely excused",
        stats.get("holes_excused") == [YESTERDAY],
        f"excused={stats.get('holes_excused')!r}",
    )
    check(
        "arm 3 — cadence_held is STILL False (staleness is not excused)",
        stats.get("cadence_held") is False,
        f"cadence_held={stats.get('cadence_held')!r} state={stats.get('state')!r}",
    )

def leg_split_bites() -> None:
    """The bite proof: neuter the split each way and require the matching arm to fail.

    `excuse everything` must make arm 2 read HELD (so arm 2's assertion is the one that
    catches a mute), and `excuse nothing` must make arm 1 read DEGRADED (so arm 1's assertion
    is the one that catches a fix that never fires). Restored in a `finally`, because a
    monkeypatched module left behind would corrupt every later leg in this process.
    """
    original = audit.split_cadence_holes
    try:
        audit.split_cadence_holes = lambda holes, exemptions: (list(holes), [])  # type: ignore[assignment]
        with tempfile.TemporaryDirectory() as tmp:
            ledger, scores, table = build_fixture(
                Path(tmp), artifacts=[YESTERDAY, TODAY], rows=[TODAY],
                hours_ago=FRESH_HOURS, exempt=[],
            )
            muted = _cadence(ledger, scores, table)
        check(
            "bite — excusing everything makes arm 2 read HELD (arm 2 discriminates)",
            muted.get("cadence_held") is True,
            f"cadence_held={muted.get('cadence_held')!r}",
        )

        audit.split_cadence_holes = lambda holes, exemptions: ([], list(holes))  # type: ignore[assignment]
        with tempfile.TemporaryDirectory() as tmp:
            ledger, scores, table = build_fixture(
                Path(tmp), artifacts=[YESTERDAY, TODAY], rows=[TODAY],
                hours_ago=FRESH_HOURS, exempt=[YESTERDAY],
            )
            ignoring = _cadence(ledger, scores, table)
        check(
            "bite — excusing nothing makes arm 1 read DEGRADED (arm 1 discriminates)",
            ignoring.get("cadence_held") is False,
            f"cadence_held={ignoring.get('cadence_held')!r}",
        )
    finally:
        audit.split_cadence_holes = original  # type: ignore[assignment]

def leg_surface() -> None:
    """The surfaces exist and are wired: one loader, one split, one label."""
    for name in ("load_cadence_exemptions", "split_cadence_holes", "render_cadence_label"):
        check(
            f"surface — audit.{name} exists",
            getattr(audit, name, None) is not None,
        )
    # The crosscheck gate must CALL the shared loader, not carry a second parser: one reader
    # for one table is this repo's law, and a copy is the defect the loader was extracted for.
    gate = (REPO / "tests" / "test_audit_cadence_artifact_crosscheck.py").read_text(encoding="utf-8")
    check(
        "surface — the crosscheck gate delegates to audit.load_cadence_exemptions",
        "audit.load_cadence_exemptions" in gate,
        "the gate still parses the table itself (two readers for one table)",
    )

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    # `--exemptions` is accepted for parity with the crosscheck gate's override, but every arm
    # builds its own throwaway table and passes it explicitly; an unrecognised argument is a
    # usage error rather than a silent no-op.
    while args:
        flag = args.pop(0)
        if flag == "--exemptions" and args:
            args.pop(0)
            continue
        print(f"FAIL: unrecognised argument {flag!r}")
        return 1

    print("Gate: the cadence verdict leg consumes the crosscheck's exemption table (#181)")
    print("  predicate: an admitted hole stops reding the verdict, stays printed, and never excuses a stale clock")
    leg_exemption_holds_and_stays_visible()
    leg_without_exemption_still_reds()
    leg_staleness_is_never_excused()
    leg_split_bites()
    leg_surface()

    if FAILURES:
        print(f"FAIL: {len(FAILURES)} violation(s)")
        for name in FAILURES:
            print(f"  - {name}")
        return 1
    print("PASS: admitted holes are excused but visible, unadmitted holes still red, staleness never excused")
    return 0

if __name__ == "__main__":
    sys.exit(main())
