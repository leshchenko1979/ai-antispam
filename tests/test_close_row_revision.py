#!/usr/bin/env python3
"""Gate: a close row's receipt names the revision it measured.

Origin (issue #63). A close row is the ledger's completion claim: it says a work unit is
finished. Its detail carries receipts — gate counts, row counts, verify exit codes — and
those receipts were TRUE of the working tree the author measured. Nothing required them
to name WHICH revision that was, and no gate read the receipt at all. So the row is not
false; it is UNCHECKABLE: a reader cannot tell whether "27 gates, 0 FAIL" describes the
tree that shipped or a tree that has since moved four commits.

The sharpening. SKILL.md §Verdicts and claims already says verdict verbs need a receipt. This adds the
missing half — the receipt must name the revision it measured. Without it a receipt
degrades into testimony: an assertion about a tree nobody can identify.

The rule, in two parts — the shape `tests/test_score_gate_recorded.py` already uses for
`score` rows, REUSED rather than reinvented:

1. **Every `close` row written on or after the invariant lands carries `head=<sha>`**,
   the revision its receipts describe. The sha makes the row checkable against the
   repository instead of a claim about a tree that has since moved.
2. **Rows written before the invariant are excused, and said so.** Reported as
   `excused:` with their count, never folded into a bare "clean" — so "clean" and
   "excused" are never the same output. Nothing is backfilled: a revision written today
   for a close that predates the rule would be a falsified record, not a repair
   (#52 clause 2(a), #53 clause 7).

The predicate reads the FIELD, never the prose
----------------------------------------------
Measured when this landed: a loose hex-shaped pattern matches 30 of 54 close rows, but
only 4 carry `head=`. A predicate that accepted any hex token would pass 30 rows whose
revision is not actually declared — and a hex-shaped token is not even necessarily a
revision. Two of the 30 (n=349, n=353) match only inside the append tool's own telemetry
trailer (`tokens_out=`), which is machine-written and names no revision at all; seven
more cite a 10-digit GitHub comment id that `git cat-file -t` does not resolve as an
object (n=10, 303, 341, 368, 370, 372, 374). So the value is validated as a FIELD: a
`head=` token whose value is hex and at least 7 chars. This is #53 clause 4's discipline,
whose three live instances there were prose misread as fields.

The boundary is DECLARED, and this file SHIPS (issue #78, ruled n=515 clause 4)
-------------------------------------------------------------------------------
This file used to carry a section titled *"Why this is NOT paired into TEMPLATE"*. Its
argument was that the predicate reads `evidence/ledger.jsonl`, which is FACTORY DATA — a
bootstrapped factory has its own ledger, its own history and its own invariant date, so
shipping this file would assert another factory's boundary against it. The argument was
RIGHT about the hardcoded shape and WRONG only in concluding the gate cannot ship at all:
it is SUPERSEDED by the declared-parameter form, not discarded. The logic is universal;
the boundary is a factory parameter, and a parameter can be declared.

So the boundary moves out of this file and into `docs/ledger-invariants.json`, the
factory's own declaration, read through `tests/ledger_boundary.py` (shared with
`test_score_gate_recorded.py`, so the class has one implementation). A tree that has not
declared a boundary SKIPS with a stated reason — never a silent pass, and never a foreign
boundary. A tree with no ledger at all skips for the same reason: `TEMPLATE/evidence/`
does not exist, because the ledger is BOOTSTRAP-created.

The population guard is PROPORTIONAL (#78 clause c). The `>= 50` floor is dropped: it
fails a factory whose history is younger than 50 closes, and a floor cannot be both
universal and true. An empty post-boundary population skips with its reason instead, so
this gate either verifies a non-empty population or says why it examined nothing.

A close's receipts may live in a DECLARED SIBLING repository (#173)
-------------------------------------------------------------------
The existence leg resolves a declared `head=<sha>` against an OBJECT DATABASE, and the
population it judges is the SERVICE-BOARD rows — the bare `#N` subjects whose receipts
this repository carries. That split is honest about the namespace a subject's FORM
declares, and it was wrong about `n=620`: the close for service-board `#170` declares
`head=68beb20` in its canonical run, and that sha is a REAL commit — in
`/root/ai-antispam-outreach`, subject `#170` — that this repository does not and should
not carry. The row is TRUE, the ledger is append-only and the row is pushed, so its
repair space is EMPTY: the defect was in the READING, and the audit went DEGRADED on a
row nobody could repair.

The remedy is the one this gate already applies to `n=95`'s campaign namespace, stated
rather than left to inference. Two halves:

1. **A new OPTIONAL companion token, `head_repo=<label>`.** The bare `head=<sha>` stays
   the revision — it is the field `declared_revision` reads and the write path refuses to
   omit — and `head_repo` says WHICH declared repository resolves it. The label must be
   in `docs/ledger-repos.json`, the factory's own map of sibling checkouts, read from the
   tree under judgement through `field_predicate.load_repo_map`. A label the map does not
   carry FAILS CLOSED, naming the token, the unknown label and the map path: an
   unresolvable name is indistinguishable from a row whose receipts live nowhere, which
   is the vacuous-pass shape this repo forbids. An ABSENT map is legitimate — a factory
   that declares no sibling — and is NOT an error.
2. **A LEGACY bare row is AUTO-CLASSIFIED, and printed.** A row that declares no
   `head_repo` and whose `head=` does not resolve in this repository is then tried
   against every DECLARED sibling. If it resolves in one, the row is PRINTED under the
   existing `foreign-namespace:` class naming the sibling it resolved in, and it does not
   fail; if it resolves nowhere, it FAILS exactly as before. This is the same remedy the
   gate applies to `n=95`: a TRUE row whose receipts live in another repository must be
   PRINTED, never failed and never silently dropped. Auto-classifying it is honest
   because the alternative is a false RED on a row whose repair space is empty — and
   because the print names the repository that DOES carry it, so the reader can check the
   claim rather than take it.

The map is DECLARED, so this gate still SHIPS: it reads `docs/ledger-repos.json` from the
tree it judges, a tree that declares nothing behaves exactly as it did before, and no
factory's repo names or row numbers live in this file.

Run:  python3 -m pytest tests/test_close_row_revision.py -q
Exit: 0 clean, fully excused, or skipped-with-reason; non-zero on any post-boundary close
      without a revision, on a revision that resolves in no declared repository, or on a
      declaration this tree cannot honour.
"""

from __future__ import annotations

import inspect
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledger_boundary import (  # noqa: E402
    GateError,
    SkipGate,
    boundary_and_rows,
    declared_boundary,
    parse_ts,
    population_skip_reason,
    post_boundary_rows,
    synthetic_tree,
)

REPO = Path(__file__).resolve().parent.parent

# The ONE field predicate, shared with `tests/test_ledger_schema.py` and
# `tools/ledger.py`. Imported by module name so a staged throwaway `tools/` resolves it
# the same way — see tools/field_predicate.py.
sys.path.insert(0, str(REPO / "tools"))
from field_predicate import (  # noqa: E402
    REPO_KEY,
    REPO_MAP_REL,
    declared_repo,
    declared_revision,
    keyed_value,
    load_repo_map,
)

# The key this gate's boundary is declared under, in the factory's own
# `docs/ledger-invariants.json`. The key is the gate's own name, so the declaration says
# which invariant each date belongs to.
INVARIANT_KEY = "close_row_revision"

REVISION_FIELD = "head"
REVISION_KEY = f"{REVISION_FIELD}="
_HEX = set("0123456789abcdef")
_MIN_SHA = 7

# The SECOND boundary this gate declares, and why it needs one (#190). The missing
# leg used to scan the WHOLE detail, so a row that declared its revision only in
# PROSE was credited while the existence leg skipped it and never resolved the value:
# one field judged by two predicates, with nothing printing the split. Moving that
# leg onto the canonical run makes those historical rows problems, and the instant
# that separates them is the write-path refusal's landing (#187, `ac43fe1`) — before
# it such a row could be WRITTEN; at or after it the refusal makes one unwritable, so
# one is a defect. Declared in the factory's own tree beside the invariant's own key,
# for the same reason: one factory's history must not live in a file that ships to
# every new factory. A tree that has NOT declared it gets no window at all — see
# `evaluate`, which is fail-closed here.
RUN_READ_KEY = "close_row_revision_run_read"

# The marker every prose-excused line carries. The summary counts the lines that
# START with it, so the count and the lines it counts come from ONE constant rather
# than from a second derivation of the predicate that produced them.
PROSE_EXCUSED_MARKER = "declares its revision in PROSE only"

# The ledger carries TWO subject namespaces (SKILL.md FACTORY RULES): a service-board
# item is a bare `#N` whose receipts live in THIS repository, while a campaign item is
# a descriptive stem whose artifacts live in the CAMPAIGN repository
# (leshchenko1979/ai-antispam-outreach). The existence leg resolves a declared
# revision against THIS repo's object database, so it can only judge rows whose
# receipts this repo carries. Measured 2026-09-28: n=95 (subject
# `campaign-gapfill-page-reachability`) declares head=fce72c3, a commit on the
# campaign repo that no clone of this repo can carry -- a false RED that blocked
# every canonical deploy. So the existence leg's population is the SERVICE-BOARD
# rows, and the foreign-namespace rows are PRINTED as their own class on every run
# rather than silently dropped.
_SERVICE_BOARD_SUBJECT = re.compile(r"^#\d+$")
FOREIGN_NAMESPACE_MARKER = "foreign-namespace:"
RETIRED_PRINT_MARKER = "retired:"


def _count_prefix(lines: list[str], prefix: str) -> int:
    """Count the printed lines starting with `prefix` -- one derivation, one place."""
    return sum(1 for line in lines if line.startswith(prefix))

# The DECLARED RETIREMENT surface: this gate's own factory data, read from the tree it
# judges and never inline in the gate — which is paired byte-identically into TEMPLATE/,
# so a factory's own row numbers must not live in a file that ships to every new factory.
# The skeleton is TEMPLATE/docs/ledger-retirements.example.json.
RETIREMENTS_PATH = "docs/ledger-retirements.json"

def _trailer_revision(detail: str) -> str | None:
    """The `head=<sha>` value from the row's CANONICAL RUN, or None when it declares none.

    The existence leg reads the run and never the whole detail, and the difference is
    MEASURED rather than theoretical (#104, ruled at `n=620` PART 5). `n=565` is the
    worked example: its prose quotes the FOREIGN sha `4ae1ffdb…`, which resolves, while
    its own trailer declares `3878936a…`. A whole-detail scan therefore reads a revision
    that row never measured — and the two failure directions are opposite: a quoted
    foreign sha REDs an honest row, and an EARLIER resolving prose token MASKS a
    fabricated trailer token, which is the defect this leg exists to catch.

    This is also SKILL.md §State — every surface has one writer, applied literally: the canonical run IS the row's
    declaration, so a token outside it is a quotation. And it is one field with one
    predicate — the same `trailer_tokens` the repair path and the telemetry readers use.

    The value is the FIRST `head=` in the run; the run is short and its fields are
    machine-written, so a second `head=` is a writer defect rather than a choice this
    reader should resolve.

    DELEGATES to `field_predicate.declared_revision` — the ONE reader of this field, shared
    with the write path that refuses to create the defect (#187). A second copy of this
    composition here would drift from the tool in silence, and the drift would land on
    exactly the rows the predicate exists to judge. That is not hypothetical: this gate's
    two legs disagreed for as long as the permissive one scanned the whole detail while
    this one read the run, and the disagreement is what #187 was filed about.
    """
    return declared_revision(detail, _MIN_SHA)


def _resolves(sha: str, repo: Path) -> bool:
    """True when `sha` names a commit object in `repo`. Offline — no network, no board.

    EXISTENCE is neither ANCESTRY nor TRUTH, and the bound is stated so it is not
    oversold: a fabricated sha fails, while a real sha that is the WRONG revision
    passes. Ancestry is refused as the predicate because a history rewrite leaves an
    honest revision unreachable while its object survives, so ancestry would condemn
    exactly the rows a rewrite did not touch.
    """
    return subprocess.run(
        ["git", "-C", str(repo), "cat-file", "-e", f"{sha}^{{commit}}"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0


def read_retirements(repo: Path) -> tuple[list[dict], list[str]]:
    """`(entries, problems)` for the declared retirement surface.

    An ABSENT file means no retirements — the shipped state of a new factory, and not a
    defect. A file that exists but cannot be read is a problem: a declaration that
    quietly fails to load is indistinguishable from no declaration, which is the
    vacuous-pass shape this repo forbids. A malformed ENTRY is a problem too, for the
    same reason a malformed exemption is: it would excuse nothing while looking like it
    should.
    """
    path = repo / RETIREMENTS_PATH
    if not path.exists():
        return [], []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [], [f"{RETIREMENTS_PATH} is not valid JSON — {exc}"]
    entries = data.get("retirements") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return [], [f"{RETIREMENTS_PATH} carries no 'retirements' list"]
    problems: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            problems.append(f"{RETIREMENTS_PATH}: an entry is not an object")
            continue
        missing = [
            key
            for key in ("row", "field", "false_value", "naming_row", "true_value")
            if entry.get(key) in (None, "")
        ]
        if missing:
            problems.append(
                f"{RETIREMENTS_PATH}: an entry for row {entry.get('row')} is missing "
                f"{', '.join(missing)}"
            )
    return entries, problems


def retirement_problems(
    entries: list[dict], rows: list[dict]
) -> tuple[list[str], list[str], list[str]]:
    """`(problems, matched, prints)` for the retirement entries against `rows`.

    THE ADMISSION RULE, and it is a proof obligation rather than a lookup: an entry is
    admitted ONLY when the ledger CARRIES its naming row AND that row's detail carries
    the false value VERBATIM. The naming row is what makes a retirement auditable — it
    is the row that says "this value was wrong and here is the right one" — so a
    declaration whose naming row is absent is a gate ERROR, never a silent pass. An
    entry that matches no unresolvable token is an error too: it would inflate the
    visible debt while excusing nothing, the same shape as a stale exemption.

    `prints` is what every run shows, so clean / excused / retired are three DIFFERENT
    outputs and never the same one.
    """
    by_n = {row.get("n"): row for row in rows}
    problems: list[str] = []
    matched: list[str] = []
    prints: list[str] = []
    for entry in entries:
        row_n, naming_n = entry.get("row"), entry.get("naming_row")
        false_value, true_value = entry.get("false_value"), entry.get("true_value")
        target = by_n.get(row_n)
        naming = by_n.get(naming_n)
        if target is None:
            problems.append(
                f"{RETIREMENTS_PATH}: the entry for row {row_n} names a row this ledger "
                f"does not carry — an admission is proved against a row, never asserted"
            )
            continue
        if naming is None:
            problems.append(
                f"{RETIREMENTS_PATH}: the entry for row {row_n} names row {naming_n} as "
                f"its naming row, and this ledger does not carry it — a retirement whose "
                f"naming row is absent is not admitted"
            )
            continue
        if false_value not in str(naming.get("detail") or ""):
            problems.append(
                f"{RETIREMENTS_PATH}: the entry for row {row_n} claims row {naming_n} "
                f"names {false_value} verbatim, and that row's detail does not carry it"
            )
            continue
        if _trailer_revision(str(target.get("detail") or "")) != false_value:
            problems.append(
                f"{RETIREMENTS_PATH}: the entry for row {row_n} retires {false_value}, "
                f"which is not the value that row's canonical run declares — a stale "
                f"retirement excuses nothing"
            )
            continue
        matched.append(false_value)
        prints.append(
            f"retired: n={row_n} declares {REVISION_FIELD}={false_value} "
            f"(unresolvable), retired by n={naming_n} naming it verbatim; the row's "
            f"measured revision is {REVISION_FIELD}={true_value}"
        )
    return problems, matched, prints


def _is_git_work_tree(repo: Path) -> bool:
    """True when `repo` is inside a git work tree, so an object database exists."""
    return (
        subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode
        == 0
    )


def _is_service_board_subject(subject: object) -> bool:
    """True when the subject is a bare service-board `#N` reference.

    The ledger holds two namespaces and only one of them resolves here. A campaign
    stem names a work unit whose artifacts live in the campaign repository, so its
    `head=` is not a revision of this repo and the existence leg must not judge it.
    """
    return bool(_SERVICE_BOARD_SUBJECT.match(str(subject or "")))


def close_row_revision_existence_problems(
    population: list[dict],
    repo: Path,
    retired_values: set[str],
    repo_map: dict[str, str] | None = None,
) -> tuple[list[str], int, str | None, list[str]]:
    """`(problems, checked, reason, prints)` over an ALREADY-SPLIT post-boundary population.

    Every row declaring a shape-valid `head=` in its canonical run must have that value
    RESOLVE to a commit object in the repository the row NAMES — the ledger's own object
    database when it names none, or the DECLARED sibling its `head_repo=<label>` token
    names (#173). The count examined is returned rather than kept, because the population
    is a property of the INSTANT: the ruling recorded 33 tokens at its landing and the same
    read measures 37 now, so a gate that asserted a constant would go red for the one
    reason that is not a defect. It PRINTS what it examined, and a run that examined
    nothing is visible as such rather than reading as a clean one.

    `reason` is set when the tree under judgement carries no object database at all — a
    synthetic fixture, or a tree whose git is unavailable. That is a STATED inability to
    judge rather than a verdict: reporting "does not resolve" for every token in such a
    tree would be a false-RED generator, and returning a silent clean would be the
    vacuous pass this repo forbids. The caller turns it into a skip.

    A token equal to an ADMITTED retirement's false value is passed over here and printed
    by the caller, so clean / excused / retired stay three different outputs.

    THE THREE RESOLUTION ARMS, and why they are not one (#173):

      * a row declaring `head_repo=<label>` is resolved in THAT repository, and a label
        the declared map does not carry is a PROBLEM naming the token, the label and the
        map path — fail closed, because an unresolvable label is indistinguishable from a
        row whose receipts live nowhere;
      * a row declaring NO `head_repo` whose sha does not resolve here is tried against
        every DECLARED sibling, and one that resolves in a sibling is PRINTED under
        `FOREIGN_NAMESPACE_MARKER` naming that sibling instead of failing. This is the
        auto-classification of a LEGACY row — the `n=620` shape, whose repair space is
        empty because the ledger is append-only and the row is pushed — and it is the same
        remedy the gate already applies to `n=95`'s campaign namespace: a TRUE row whose
        receipts live elsewhere is PRINTED, never failed and never silently dropped;
      * a row that resolves NOWHERE is a problem, exactly as before.

    `prints` carries the foreign-namespace lines this leg itself produced, so the caller
    counts them with the same `_count_prefix` derivation it uses for the namespace split —
    one count, no second derivation.
    """
    repo_map = repo_map or {}
    if not _is_git_work_tree(repo):
        return (
            [],
            0,
            f"the existence leg could not run: {repo} is not a git work tree, so it "
            f"carries no object database to resolve a declared revision against",
            [],
        )
    problems: list[str] = []
    prints: list[str] = []
    checked = 0
    for row in population:
        n = row.get("n")
        detail = str(row.get("detail") or "")
        sha = _trailer_revision(detail)
        if sha is None:
            continue
        checked += 1
        if sha in retired_values:
            continue
        declared_name = declared_repo(detail)
        if declared_name is not None:
            if declared_name not in repo_map:
                problems.append(
                    f"n={n} declares {REPO_KEY}={declared_name}, which is not a repository "
                    f"this factory declares — the lawful names come from {REPO_MAP_REL}, "
                    f"and a name the map does not carry cannot resolve anywhere"
                )
                continue
            target = Path(repo_map[declared_name])
            if _resolves(sha, target):
                continue
            # A DECLARED sibling whose CHECKOUT IS ABSENT cannot judge this row either
            # (#177). The bare-`head=` arm below already refuses to condemn a revision it
            # could never read, but this arm reached its verdict without that guard,
            # which made `head_repo=` STRICTLY WORSE than naming nothing: green on the
            # host (checkout present), red on every CI runner (checkout absent) — #173
            # recreated one surface over. ABSENT is a stated INABILITY TO JUDGE: never a
            # pass (vacuous) and never a fail (condemning a row on a blind instrument).
            if not (target / ".git").exists():
                prints.append(
                    f"{FOREIGN_NAMESPACE_MARKER} n={n} subject={row.get('subject')!r} -- "
                    f"its receipts live in another repository: {REVISION_KEY}{sha} with "
                    f"{REPO_KEY}={declared_name} does not resolve here, and that declared "
                    f"sibling checkout ({target}) is ABSENT on this host, so this row is "
                    f"NOT JUDGED here — a checkout that is not present cannot condemn a "
                    f"revision it was never able to read"
                )
                continue
            problems.append(
                f"n={n} declares {REVISION_KEY}{sha} with {REPO_KEY}={declared_name}, "
                f"which does not resolve to a commit in that declared repository "
                f"({target}) — a receipt must name a revision that exists"
            )
            continue
        if _resolves(sha, repo):
            continue
        # A declared sibling whose CHECKOUT IS ABSENT cannot judge this row, and an
        # instrument that cannot see must not return a verdict. CI runners carry no
        # sibling checkout, so failing here would recreate #173 one surface over: green
        # on the host, red in CI, deploys blocked either way. The row is PRINTED as
        # not-judged rather than passed (a silent pass would be the vacuous shape) and
        # rather than failed (which would condemn it on an absent instrument).
        absent = sorted(
            name for name, path in repo_map.items()
            if not (Path(path) / ".git").exists()
        )
        sibling = next(
            (name for name, path in sorted(repo_map.items())
             if _resolves(sha, Path(path))),
            None,
        )
        if sibling is not None:
            prints.append(
                f"{FOREIGN_NAMESPACE_MARKER} n={n} subject={row.get('subject')!r} -- its "
                f"receipts live in another repository: {REVISION_KEY}{sha} does not "
                f"resolve here but DOES resolve in the declared sibling "
                f"{sibling} ({repo_map[sibling]}), so the existence leg judges it there"
            )
            continue
        if absent:
            prints.append(
                f"{FOREIGN_NAMESPACE_MARKER} n={n} subject={row.get('subject')!r} -- its "
                f"receipts live in another repository: {REVISION_KEY}{sha} does not "
                f"resolve here, and {len(absent)} declared sibling checkout(s) "
                f"({', '.join(absent)}) are ABSENT on this host, so this row is NOT "
                f"JUDGED here — a checkout that is not present cannot condemn a revision "
                f"it was never able to read"
            )
            continue
        problems.append(
            f"n={n} declares {REVISION_KEY}{sha}, which does not resolve to a commit "
            f"in this repository"
            + (
                f" nor in any repository declared in {REPO_MAP_REL}"
                if repo_map
                else f" (and this factory declares no sibling in {REPO_MAP_REL})"
            )
            + " — a receipt must name a revision that exists"
        )
    return problems, checked, None, prints


def close_row_revision_problems(
    rows: list[dict],
    boundary_text: str,
    run_boundary_text: str,
) -> tuple[list[str], list[str]]:
    """Return (problems, excused) for the `close` rows of a ledger.

    `problems` names every post-boundary close row that does not declare a readable
    revision IN ITS CANONICAL RUN; `excused` names every pre-boundary row, plus — with
    `PROSE_EXCUSED_MARKER` — every row in the historical window between the two
    boundaries whose declaration is prose-only, so the two are never conflated.

    BOTH boundaries are the DECLARED text verbatim, so an excused line quotes the date the
    factory declared rather than one this file carries. This leg reads the field through
    `field_predicate.declared_revision` — the SAME predicate the existence leg uses and the
    same one the write path enforces — because one field judged by two predicates is how
    the split this function now reports came to exist (#190, and the one-field-one-predicate
    rule SKILL.md §State — every surface has one writer states).
    """
    boundary = parse_ts(boundary_text)
    run_boundary = parse_ts(run_boundary_text)
    problems: list[str] = []
    excused: list[str] = []

    for row in rows:
        if row.get("event") != "close":
            continue
        n, ts = row.get("n"), row.get("ts", "")
        try:
            when = parse_ts(ts)
        except (ValueError, TypeError):
            problems.append(f"n={n}: unparseable ts {ts!r}")
            continue
        if when < boundary:
            excused.append(f"n={n} ({ts}) predates the declared boundary ({boundary_text})")
            continue
        if declared_revision(str(row.get("detail") or ""), _MIN_SHA) is not None:
            continue
        if when < run_boundary:
            excused.append(
                f"{PROSE_EXCUSED_MARKER} (n={n}, {ts}) — before the run-read boundary "
                f"({run_boundary_text}) such a row could still be written, and it is "
                f"excused rather than repaired: a revision recorded today for a row that "
                f"predates the rule would be a falsified record"
            )
            continue
        problems.append(
            f"n={n} ({ts}) does not declare the revision its receipts describe in its "
            f"canonical run (expected a readable {REVISION_KEY}<sha> field there; a "
            f"revision cited in prose is a QUOTATION the existence leg never resolves)"
        )

    return problems, excused

def evaluate(repo: Path) -> tuple[str, str, list[str], list[str], int, list[str]]:
    """`(status, reason, problems, excused, checked, prints)` over `repo` — the core.

    `status` is `"pass"`, `"skip"` or `"fail"`. A real problem always outranks a skip:
    the population guard runs only on an otherwise-clean ledger, so a defect is never
    hidden behind "there was nothing to judge".

    `checked` is the EXISTENCE leg's own count — post-boundary close rows whose canonical
    run declares a shape-valid `head=` and whose value was resolved — while `excused` is
    the pre-boundary population the shape leg set aside. `prints` carries the admitted
    retirement declarations, so clean / excused / retired are three different outputs
    rather than one.
    """
    try:
        boundary, boundary_text, rows = boundary_and_rows(repo, INVARIANT_KEY)
    except SkipGate as exc:
        return "skip", str(exc), [], [], 0, []
    except GateError as exc:
        return "fail", "", list(exc.problems), [], 0, []

    # The run-read boundary is read HERE and is FAIL-CLOSED when absent: a tree that
    # has not declared it gets no prose-excuse window, so every post-boundary row is
    # judged by the canonical run and a prose-only one is a PROBLEM — the correct
    # verdict until that factory declares when its own rows could still be written
    # that way. A MALFORMED value FAILS, the same as the invariant's own key.
    try:
        run_boundary, run_boundary_text = declared_boundary(repo, RUN_READ_KEY)
    except SkipGate:
        run_boundary_text = boundary_text
    except GateError as exc:
        return "fail", "", list(exc.problems), [], 0, []

    problems, excused = close_row_revision_problems(
        rows, boundary_text, run_boundary_text
    )

    # The DECLARED repo map is read from the tree UNDER JUDGEMENT (#173), like the
    # boundary and for the same reason: it is factory data, and a gate that carried a
    # factory's sibling paths inline could not ship. An ABSENT file is the state of a
    # factory that declares no sibling — legitimate, NOT an error — while a file that
    # exists and cannot be read is a DEFECT, because a map that quietly fails to load
    # would read exactly like no map at all and silently drop the cross-repo arm.
    repo_map, repo_map_problems = load_repo_map(repo / REPO_MAP_REL)
    if repo_map_problems:
        return "fail", "", repo_map_problems, excused, 0, []

    # The retirement surface is read from the tree UNDER JUDGEMENT, and a declaration it
    # cannot honour is a DEFECT rather than an absence — the same reason a malformed
    # boundary fails instead of skipping. The naming row is looked up in the whole ledger,
    # because a retirement is named by a `run` row rather than by a close.
    entries, retirement_read_problems = read_retirements(repo)
    retirement_issues, retired_values, prints = retirement_problems(entries, rows)
    problems = problems + retirement_read_problems + retirement_issues

    population = post_boundary_rows(rows, boundary, "close")

    # The existence leg judges only rows whose receipts THIS repo carries. A foreign
    # namespace's revision is legitimately unresolvable here, so handing it to the
    # leg would manufacture a RED for a row that is TRUE.
    service_population = [
        row for row in population if _is_service_board_subject(row.get("subject"))
    ]
    foreign_population = [
        row for row in population if not _is_service_board_subject(row.get("subject"))
    ]
    (
        existence_problems,
        checked,
        leg_reason,
        leg_prints,
    ) = close_row_revision_existence_problems(
        service_population, repo, set(retired_values), repo_map
    )
    problems = problems + existence_problems
    prints = prints + [
        f"{FOREIGN_NAMESPACE_MARKER} n={row.get('n')} "
        f"subject={row.get('subject')!r} -- its receipts live in another "
        f"repository, so this repo's object database is not the database its "
        f"revision resolves against"
        for row in foreign_population
    ] + leg_prints

    if problems:
        return "fail", "", problems, excused, 0, prints

    reason = population_skip_reason(population, boundary_text, "close")
    if reason:
        return "skip", reason, [], excused, 0, prints

    # A leg that could not run is a STATED reason, never a clean verdict: the shape leg
    # judged its population and the existence leg did not, so the run must not print the
    # verdict of one that examined the population and found it clean.
    if leg_reason:
        return "skip", leg_reason, [], excused, 0, prints + [f"NOT RUN — {leg_reason}"]
    return "pass", "", [], excused, checked, prints

def _live_verdict() -> tuple[str, list[str], list[str], int, list[str]]:
    """The verdict for the tree this file is running in, skipping with its reason."""
    status, reason, problems, excused, checked, prints = evaluate(REPO)
    for line in excused:
        print(f"  excused: {line}")
    for line in prints:
        print(f"  {line}")
    if status == "skip":
        print(f"  SKIP: {reason}")
        pytest.skip(reason)
    if status == "fail":
        raise AssertionError(
            "close rows written after the declared boundary must name the revision their "
            "receipts describe, and that revision must EXIST:\n  " + "\n  ".join(problems)
        )
    return status, problems, excused, checked, prints

# --- live gate -------------------------------------------------------------------

def test_live_close_rows_declare_the_revision_they_measured() -> None:
    """The population is PRINTED, never asserted: it is a property of the INSTANT.

    The ruling recorded 33 tokens checked at its landing and the same read measures 37
    now, so a constant would go red for the one reason that is not a defect. A run that
    examined nothing is visible as `0 checked` rather than reading as a clean one.
    """
    _, _, excused, checked, prints = _live_verdict()
    prose_excused = [e for e in excused if e.startswith(PROSE_EXCUSED_MARKER)]
    print(
        f"close-row revision gate: {checked} post-boundary close row(s) declared a "
        f"revision IN THE CANONICAL RUN and every one RESOLVES; "
        f"{_count_prefix(prints, RETIRED_PRINT_MARKER)} retired by declaration; "
        f"{_count_prefix(prints, FOREIGN_NAMESPACE_MARKER)} foreign-namespace "
        f"(existence leg not applicable -- receipts in another repository); "
        f"{len(excused) - len(prose_excused)} excused (pre-boundary); "
        f"{len(prose_excused)} excused by the run-read boundary ({RUN_READ_KEY}) and "
        f"named above"
    )

def test_probe_the_LIVE_pass_DEPENDS_on_the_map_and_NOT_on_the_population() -> None:
    """THE NEUTER, over the LIVE population — because a green run alone proves nothing here.

    `main()` returns on `fail` BEFORE it prints `prints`, so a foreign-namespace line is
    SUPPRESSED while the gate is red and appears only once the row classifies. That makes a
    green run self-corroborating: the row could have been RESCUED by the declared map, or it
    could have LEFT the population, and both read as green.

    So the live population is judged twice over the SAME rows, changing ONE thing — the map.
    The discriminating assertions are that `checked` is IDENTICAL in both arms (nothing left
    the population) and that every row the map RESCUED is a row the empty map CONDEMNS.

    Nothing here names a row: the population and the rescued rows are derived from the tree
    under judgement, so this probe holds in any factory that declares a sibling — and a
    factory that declares none skips it rather than failing, because the arm it proves
    cannot exist there.
    """
    boundary, _boundary_text, rows = boundary_and_rows(REPO, INVARIANT_KEY)
    population = [
        row for row in post_boundary_rows(rows, boundary, "close")
        if _is_service_board_subject(row.get("subject"))
    ]
    repo_map, map_problems = load_repo_map(REPO / REPO_MAP_REL)
    assert map_problems == [], map_problems
    if not repo_map:
        pytest.skip(f"{REPO_MAP_REL} declares no sibling in this tree, so there is no "
                    f"cross-repo arm for this probe to neuter")

    rescued, checked_with, _, prints = close_row_revision_existence_problems(
        population, REPO, set(), repo_map
    )
    condemned, checked_without, _, _ = close_row_revision_existence_problems(
        population, REPO, set(), {}
    )

    # ONE population: the two arms examined the same rows, so the verdict difference cannot
    # be the row leaving the population.
    assert checked_with == checked_without > 0, (
        checked_with, checked_without, len(population))

    foreign = [line for line in prints if line.startswith(FOREIGN_NAMESPACE_MARKER)]
    if not foreign:
        pytest.skip("no live row resolves in a declared sibling, so the map is not "
                    "exercised and this neuter would prove nothing")

    # EVERY rescued row is a condemned row once the map is empty — same row, same code, one
    # declaration changed. This is the half that separates a real rescue from a row that
    # quietly left the population.
    rescued_ns = set(re.findall(r"\bn=\d+\b", " ".join(foreign)))
    condemned_ns = set(re.findall(r"\bn=\d+\b", " ".join(condemned)))
    assert rescued_ns <= condemned_ns, (
        f"the rows the map RESCUED ({sorted(rescued_ns)}) are not the rows an empty map "
        f"CONDEMNS ({sorted(condemned_ns)}), so the green does not come from the map lookup"
    )

    # And the rescue is STRICTLY an improvement: the empty map has at least one problem the
    # declared map does not, which is the row the map resolved.
    assert len(condemned) > len(rescued), (len(rescued), len(condemned))

# --- probes: the tree the gate runs in, then the predicate it applies --------------

def _close(n: int, ts: str, detail: str) -> dict:
    return {
        "n": n,
        "ts": ts,
        "event": "close",
        "actor": "worker",
        "subject": "#1",
        "detail": detail,
    }

def test_probe_a_tree_with_no_ledger_skips_with_a_stated_reason(tmp_path: Path) -> None:
    """`TEMPLATE/evidence/` does not exist — the ledger is BOOTSTRAP-created. A gate
    that RAISED here was RED on the very tree it ships to (#78, #76's class)."""
    status, reason, problems, _, _, _ = evaluate(synthetic_tree(tmp_path / "bare"))
    assert status == "skip", (status, reason, problems)
    assert "evidence/ledger.jsonl" in reason and "BOOTSTRAP" in reason, reason

def test_probe_a_tree_with_no_declared_boundary_skips_with_a_stated_reason(
    tmp_path: Path,
) -> None:
    """A factory that has not adopted the invariant has no boundary to judge against —
    and that is a STATED skip, never a silent pass and never a foreign boundary."""
    tree = synthetic_tree(
        tmp_path / "undeclared",
        rows=[_close(1, "2026-09-19T06:00:00Z", "Closed. audit -> HEALTHY (PASS).")],
    )
    status, reason, _, _, _, _ = evaluate(tree)
    assert status == "skip", (status, reason)
    assert "ledger-invariants.json" in reason and "DECLARED factory parameter" in reason, reason

def test_probe_a_declaration_missing_this_key_skips(tmp_path: Path) -> None:
    """One declaration file serves every ledger invariant; a key a factory has not
    declared skips for that gate alone."""
    tree = synthetic_tree(
        tmp_path / "other-key",
        rows=[_close(1, "2026-09-19T06:00:00Z", "Closed. audit -> HEALTHY (PASS).")],
        invariants={"score_gate_recorded": "2026-09-18T10:04:05Z"},
    )
    status, reason, _, _, _, _ = evaluate(tree)
    assert status == "skip", (status, reason)
    assert INVARIANT_KEY in reason, reason

def test_probe_a_synthetic_tree_fails_a_close_row_with_no_revision(tmp_path: Path) -> None:
    """THE PROPERTY SURVIVES THE DECLARED FORM. Making the boundary a parameter must not
    cost the gate its teeth: a post-boundary close row with no revision still FAILS."""
    tree = synthetic_tree(
        tmp_path / "offending",
        rows=[_close(1, "2026-09-19T06:00:00Z", "Closed. audit -> HEALTHY (PASS).")],
        invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"},
    )
    status, _, problems, _, _, _ = evaluate(tree)
    assert status == "fail", (status, problems)
    assert problems and "does not declare the revision" in problems[0], problems

def test_probe_a_compliant_synthetic_tree_is_not_condemned(tmp_path: Path) -> None:
    """A synthetic fixture has no object database, so the existence leg CANNOT judge it.

    The honest outcome is a STATED skip carrying that reason — never a pass it did not
    earn, and never a false RED from resolving every token against a tree that has no
    objects. (A pass is proven against the real repository by the live gate below; the
    fabricated/resolvable pair is proven directly in the probe that follows.)
    """
    tree = synthetic_tree(
        tmp_path / "compliant",
        rows=[
            _close(
                1,
                "2026-09-19T06:00:00Z",
                "Closed. Receipts taken at head=deadbeef985b0f1a6c8919c362a0a56ec7d0d42e.",
            )
        ],
        invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"},
    )
    status, reason, problems, _, checked, prints = evaluate(tree)
    assert (status, problems, checked) == ("skip", [], 0), (status, reason, problems)
    assert "not a git work tree" in reason, reason
    assert any("NOT RUN" in line for line in prints), prints

def test_probe_the_boundary_comes_from_the_declaration_not_this_file(
    tmp_path: Path,
) -> None:
    """(b): the date is READ. The same row is post-boundary under one declaration and
    pre-boundary under another, and this file carries neither."""
    row = _close(1, "2026-09-19T06:00:00Z", "Closed. audit -> HEALTHY (PASS).")
    early = synthetic_tree(
        tmp_path / "early", rows=[row], invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"}
    )
    late = synthetic_tree(
        tmp_path / "late", rows=[row], invariants={INVARIANT_KEY: "2026-09-19T07:00:00Z"}
    )
    assert evaluate(early)[0] == "fail", "the declared boundary was not applied"
    status, _, problems, excused, _, _ = evaluate(late)
    assert (status, problems) == ("skip", []), (status, problems)
    assert excused and "2026-09-19T07:00:00Z" in excused[0], excused

def test_probe_the_missing_leg_reads_the_canonical_run(tmp_path: Path) -> None:
    """(#190) ONE field, ONE predicate — and the split is PRINTED, never hidden.

    The discriminator is a row whose only `head=` sits in PROSE, which the existence leg
    never resolves. Before the run-read boundary such a row is EXCUSED and printed, so an
    excused run is never readable as an unexamined one; at or after it the SAME row is a
    PROBLEM naming it. Both halves run over one synthetic ledger, so the boundary is the
    only thing that differs between them.
    """
    prose = "Closed. its receipts describe head=f1a7cfa29 in prose only"
    tree = synthetic_tree(
        tmp_path / "split",
        rows=[
            _close(1, "2026-09-26T10:00:00Z", prose),
            _close(2, "2026-09-27T03:00:00Z", prose),
        ],
        invariants={
            INVARIANT_KEY: "2026-09-19T05:05:49Z",
            RUN_READ_KEY: "2026-09-27T02:16:26Z",
        },
    )
    status, _, problems, excused, _, _ = evaluate(tree)
    assert status == "fail", (status, problems)
    assert [p for p in problems if "n=2" in p], problems
    assert not [p for p in problems if "n=1" in p], problems
    prose_excused = [e for e in excused if e.startswith(PROSE_EXCUSED_MARKER)]
    assert prose_excused and "n=1" in prose_excused[0], excused
    assert not [e for e in excused if "n=2" in e], excused

def test_probe_no_run_read_boundary_excuses_nothing(tmp_path: Path) -> None:
    """The second key is FAIL-CLOSED: undeclared, a prose-only row is a PROBLEM rather
    than silently excused by a boundary nobody declared."""
    tree = synthetic_tree(
        tmp_path / "no-run-boundary",
        rows=[_close(1, "2026-09-26T10:00:00Z",
                     "Closed. its receipts describe head=f1a7cfa29 in prose only")],
        invariants={INVARIANT_KEY: "2026-09-19T05:05:49Z"},
    )
    status, _, problems, excused, _, _ = evaluate(tree)
    assert status == "fail" and problems, (status, problems)
    assert not [e for e in excused if e.startswith(PROSE_EXCUSED_MARKER)], excused

def test_probe_an_empty_population_skips_rather_than_passing(tmp_path: Path) -> None:
    """(c), PROPORTIONAL: a young factory whose history predates the boundary — or holds
    no close at all — skips with its reason instead of passing vacuously."""
    tree = synthetic_tree(
        tmp_path / "young",
        rows=[_close(1, "2026-09-19T04:00:00Z", "Closed. no revision field.")],
        invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"},
    )
    status, reason, problems, excused, checked, _ = evaluate(tree)
    assert (status, problems, checked) == ("skip", [], 0), (status, reason, problems)
    assert "population is empty" in reason, reason
    assert len(excused) == 1, excused

def test_probe_an_empty_ledger_skips(tmp_path: Path) -> None:
    tree = synthetic_tree(
        tmp_path / "empty-ledger", rows=[], invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"}
    )
    status, reason, _, _, _, _ = evaluate(tree)
    assert status == "skip" and "carries no rows" in reason, (status, reason)

def test_probe_a_malformed_declaration_fails_rather_than_raising(tmp_path: Path) -> None:
    """A declared parameter that cannot be read is a DEFECT, not an absence: skipping it
    would hide a broken declaration behind the same output as no declaration."""
    tree = synthetic_tree(
        tmp_path / "malformed",
        rows=[_close(1, "2026-09-19T06:00:00Z", "Closed. head=deadbeef985b0f1a6c8919c362a0a56ec7d0d42e")],
        declaration="{ this is not json",
    )
    status, _, problems, _, _, _ = evaluate(tree)
    assert status == "fail" and problems, (status, problems)
    assert "not valid JSON" in problems[0], problems

def test_probe_an_unreadable_declared_boundary_fails(tmp_path: Path) -> None:
    tree = synthetic_tree(
        tmp_path / "bad-date",
        rows=[_close(1, "2026-09-19T06:00:00Z", "Closed. head=deadbeef985b0f1a6c8919c362a0a56ec7d0d42e")],
        invariants={INVARIANT_KEY: "yesterday"},
    )
    status, _, problems, _, _, _ = evaluate(tree)
    assert status == "fail", (status, problems)
    assert "not a readable ISO-8601 timestamp" in problems[0], problems

def test_probe_a_corrupt_ledger_line_fails_rather_than_raising(tmp_path: Path) -> None:
    tree = synthetic_tree(
        tmp_path / "corrupt", invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"}
    )
    (tree / "evidence/ledger.jsonl").write_text('{"n": 1}\nnot a row\n', encoding="utf-8")
    status, _, problems, _, _, _ = evaluate(tree)
    assert status == "fail", (status, problems)
    assert "is not a JSON row" in problems[0], problems

def test_probe_the_population_guard_is_proportional() -> None:
    """(c): the guard scales with the tree. An empty population is a REASON; a non-empty
    one is None, whatever its size — there is no floor left to fail a young factory."""
    assert population_skip_reason([], "2026-09-19T05:00:00Z", "close") is not None
    assert population_skip_reason([{"n": 1}], "2026-09-19T05:00:00Z", "close") is None

# --- probes: the predicate must reject bad input, not only accept good ------------

_PROBE_BOUNDARY = "2026-09-19T05:00:00Z"

_OK = {
    "n": 900,
    "ts": "2026-09-19T06:00:00Z",
    "event": "close",
    "detail": "Closed. Receipts taken at head=deadbeef985b0f1a6c8919c362a0a56ec7d0d42e.",
}

def test_probe_accepts_a_compliant_close_row() -> None:
    problems, excused = close_row_revision_problems([_OK], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems == [] and excused == [], (problems, excused)

def test_probe_rejects_a_close_row_with_no_revision() -> None:
    row = {**_OK, "detail": "Closed. audit -> HEALTHY (PASS), 28 gates, 0 FAIL."}
    problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems and "does not declare the revision" in problems[0], problems

def test_probe_rejects_an_unreadable_revision() -> None:
    """A `head=` field whose value is not a sha is present-but-unreadable, not absent."""
    for bad in ("head=not-a-sha", "head=abc", "head=zzzzzzzz"):
        row = {**_OK, "detail": f"Closed. Receipts taken at {bad}."}
        problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
        assert problems, f"{bad!r} must not read as a declared revision"

def test_probe_rejects_a_prose_mention_without_the_field() -> None:
    """The pattern-inflation trap: a sha cited in a sentence is not a declared revision.

    Measured at landing: 30 of 54 close rows carry a sha-shaped token, only 4 carry the
    field. Accepting the prose form would pass rows whose revision is never declared.
    """
    row = {**_OK, "detail": "Closed. The fix landed at 9c2ed02 as clause 8 of the stream."}
    problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems, "a sha-shaped prose token must not satisfy the field"

def test_probe_accepts_a_row_that_describes_the_field_before_naming_it() -> None:
    """The live shape that made this gate reject its own author's close row.

    n=399 read "the head= FIELD is carried by only 4 (n=283, ...)" and only later
    "head=02e9597...". An early return on the first `head=` token rejected a row that does
    declare its revision — a false RED, and #53 clause 4's shape (prose read as a field).
    """
    row = {**_OK, "detail": (
        "Closed. The head= FIELD is carried by only 4 rows; the scan must continue past "
        "this prose to the field that follows. Receipts taken at "
        "head=deadbeef985b0f1a6c8919c362a0a56ec7d0d42e."
    )}
    problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems == [], f"a row naming its revision after describing the field must pass: {problems}"

def test_probe_rejects_a_pure_digit_comment_id() -> None:
    """n=303 cites 5737030289 — a GitHub comment id, which `git cat-file -t` does not
    resolve as an object. Ten such rows are in the live population."""
    row = {**_OK, "detail": "Closed. Receipt comment 5739522839 posted to the board."}
    problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems, "a comment id must not satisfy the revision field"

def test_probe_rejects_a_telemetry_trailer_match() -> None:
    """The append tool writes `tokens_out=<n>` into every close row — a 7+ digit run that
    a loose hex-shaped pattern matches. It names no revision: n=349 and n=353 match ONLY
    there, which is why the loose pattern would pass rows that declare nothing."""
    row = {**_OK, "detail": "Closed. gate=all-pass outcome=accepted cost_usd=4.7343 "
                            "tokens_out=16830682 turns=5 duration=308s"}
    problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems, "the telemetry trailer must not satisfy the revision field"

def test_probe_the_field_predicate_is_shared_not_reimplemented() -> None:
    """The scan's SHAPE half is the shared predicate, not a private copy (#88).

    Ledger `n=405` clause 5 ruled the class as ONE field predicate at three call sites,
    because three readings is how the class recurs: this file's own first version read
    `token.startswith("head=")` while the schema gate read every `k=v` token and the
    append guard read a substring. So the binding the scan calls must BE the shared
    function — a lookalike defined here would satisfy every behavioural probe above and
    still leave the class unfixed.
    """
    import field_predicate

    assert keyed_value is field_predicate.keyed_value, (
        "the scan must call the shared predicate, not a local re-implementation"
    )
    # And the shape the shared predicate changes at this site: a bare `head=` is a
    # MENTION. It names the field and states no value, so it declares no revision.
    row = {**_OK, "detail": "Closed. The head= field is read from the trailer; it is absent here."}
    problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems, "a bare head= mention must not satisfy the revision field"

def test_probe_rejects_an_unparseable_timestamp() -> None:
    row = {**_OK, "ts": "not-a-timestamp"}
    problems, _ = close_row_revision_problems([row], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems and "unparseable ts" in problems[0], problems

def test_probe_excuses_pre_boundary_rows_without_calling_them_clean() -> None:
    legacy = {
        "n": 368,
        "ts": "2026-09-19T04:01:30Z",
        "event": "close",
        "detail": "Closed. python3 tools/audit.py -> HEALTHY (PASS), 27 gates, 0 FAIL.",
    }
    problems, excused = close_row_revision_problems([legacy], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems == [], problems
    assert len(excused) == 1 and "predates the declared boundary" in excused[0], excused

def test_probe_ignores_non_close_events() -> None:
    other = {"n": 901, "ts": "2026-09-19T06:00:00Z", "event": "claim", "detail": "x"}
    problems, excused = close_row_revision_problems([other], _PROBE_BOUNDARY, _PROBE_BOUNDARY)
    assert problems == [] and excused == []

# --- probes: the existence leg and the declared retirement surface (#104, PART 5) --

# The fixtures below are DERIVED from the tree under judgement, never written down. This
# gate is paired byte-identically into TEMPLATE/, so a hard-coded sha would resolve only
# in the repository it was copied from: the probe would pass here and go RED in every
# factory bootstrapped from the template. Factory data lives in the factory's own
# docs/ledger-retirements.json, which is exactly what the retirement probes exercise.

def _resolvable_sha(repo: Path) -> str:
    """`repo`'s own HEAD, read live — a revision that resolves in ANY factory."""
    out = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert _resolves(out, repo), out
    return out

def _absent_sha(repo: Path) -> str:
    """A 40-hex value `repo` does NOT carry, derived from one it does and then CHECKED
    against the object database — so the probe cannot pass by accident of which shas
    happen to exist here."""
    base = _resolvable_sha(repo)
    for i in range(len(base)):
        for ch in "0123456789abcdef":
            if ch == base[i]:
                continue
            candidate = base[:i] + ch + base[i + 1 :]
            if not _resolves(candidate, repo):
                return candidate
    raise AssertionError("every one-character mutation of HEAD resolves?")

def test_probe_a_fabricated_head_fails_and_a_resolvable_one_passes(tmp_path: Path) -> None:
    """EXISTENCE, and the bound it does NOT cover, stated so it is not oversold: a
    fabricated sha fails, while a real sha that is the WRONG revision passes. Both are
    probed against the REAL repository, so the check is shown to distinguish an absent
    OBJECT from an absent repository — a synthetic tree would fail either way."""
    fabricated = _close(
        1, "2026-09-19T06:00:00Z", f"Closed. head={_absent_sha(REPO)} board=closed"
    )
    problems, checked, reason, _ = close_row_revision_existence_problems(
        [fabricated], REPO, set()
    )
    assert checked == 1 and problems and reason is None, (checked, problems, reason)
    assert "does not resolve" in problems[0], problems

    real = _close(
        2, "2026-09-19T06:00:00Z", f"Closed. head={_resolvable_sha(REPO)} board=closed"
    )
    problems, checked, reason, _ = close_row_revision_existence_problems(
        [real], REPO, set()
    )
    assert (problems, checked, reason) == ([], 1, None), (problems, checked, reason)

    # And a tree with no object database is a STATED inability to judge, never a clean
    # verdict and never a false RED — every token in such a tree would "not resolve".
    _, checked, reason, _ = close_row_revision_existence_problems(
        [fabricated], tmp_path, set()
    )
    assert checked == 0 and reason and "not a git work tree" in reason, (checked, reason)

def test_probe_the_existence_leg_reads_the_canonical_run_not_the_whole_detail() -> None:
    """`n=565`'s measured shape, and why the whole-detail scan is refused.

    The row's prose quotes a RESOLVING foreign sha while its own trailer declares an
    ABSENT one. A whole-detail scan reads the quotation and passes the row, which is
    the defect this leg exists to catch; the trailer read condemns it. The two directions
    are opposite and both are real: a quoted foreign sha REDs an honest row, and an
    EARLIER resolving prose token MASKS a fabricated trailer token.
    """
    absent, present = _absent_sha(REPO), _resolvable_sha(REPO)
    row = _close(
        1,
        "2026-09-19T06:00:00Z",
        f"Closed. The fix landed at {present} as described. board=closed head={absent}",
    )
    assert _trailer_revision(row["detail"]) == absent, _trailer_revision(row["detail"])
    problems, checked, reason, _ = close_row_revision_existence_problems(
        [row], REPO, set()
    )
    assert checked == 1 and problems and reason is None, (checked, problems, reason)
    assert absent in problems[0], problems

def test_probe_a_declared_retirement_with_its_naming_row_passes_and_prints() -> None:
    """The admission rule SATISFIED: the ledger CARRIES the naming row and that row's
    detail carries the false value VERBATIM. The entry is then PRINTED, and the token it
    retires is passed over by the existence leg rather than condemned."""
    false_value, true_value = _absent_sha(REPO), _resolvable_sha(REPO)
    entries = [
        {
            "row": 618,
            "field": REVISION_FIELD,
            "false_value": false_value,
            "naming_row": 619,
            "true_value": true_value,
        }
    ]
    target = _close(618, "2026-09-19T06:00:00Z", f"Closed. head={false_value} board=closed")
    naming = {
        "n": 619,
        "ts": "2026-09-19T06:01:00Z",
        "event": "run",
        "actor": "worker",
        "subject": "#102",
        "detail": (
            f"CORRECTION: n=618 declares head={false_value}, which does not resolve to a "
            f"commit; the revision it measured is head={true_value}."
        ),
    }
    problems, matched, prints = retirement_problems(entries, [target, naming])
    assert (problems, matched) == ([], [false_value]), (problems, matched)
    assert prints and false_value in prints[0] and "n=619" in prints[0], prints

    problems, checked, reason, _ = close_row_revision_existence_problems(
        [target], REPO, set(matched)
    )
    assert (problems, checked, reason) == ([], 1, None), (problems, checked, reason)

def test_probe_a_retirement_whose_naming_row_is_absent_is_an_error() -> None:
    """A retirement is AUDITABLE only through the row that names it, so a declaration
    whose naming row this ledger does not carry is a gate ERROR — never a silent pass."""
    false_value = _absent_sha(REPO)
    entries = [
        {
            "row": 618,
            "field": REVISION_FIELD,
            "false_value": false_value,
            "naming_row": 999,
            "true_value": _resolvable_sha(REPO),
        }
    ]
    target = _close(618, "2026-09-19T06:00:00Z", f"Closed. head={false_value} board=closed")
    problems, matched, prints = retirement_problems(entries, [target])
    assert problems and "naming row" in problems[0], problems
    assert matched == [] and prints == [], (matched, prints)

def test_probe_a_stale_retirement_excuses_nothing() -> None:
    """An entry matching no unresolvable token would inflate the visible debt while
    excusing nothing — the shape a stale exemption has, and an ERROR for the same reason.
    Here the naming row does carry the false value, so only the target's own run refutes
    it: the row declares a RESOLVING sha, and the entry is stale."""
    false_value, true_value = _absent_sha(REPO), _resolvable_sha(REPO)
    entries = [
        {
            "row": 618,
            "field": REVISION_FIELD,
            "false_value": false_value,
            "naming_row": 619,
            "true_value": true_value,
        }
    ]
    target = _close(618, "2026-09-19T06:00:00Z", f"Closed. head={true_value} board=closed")
    naming = {
        "n": 619,
        "ts": "2026-09-19T06:01:00Z",
        "event": "run",
        "actor": "worker",
        "subject": "#102",
        "detail": f"notes that head={false_value} was the wrong value",
    }
    problems, matched, _ = retirement_problems(entries, [target, naming])
    assert problems and "stale retirement" in problems[0], problems
    assert matched == [], matched

def test_probe_an_absent_retirement_file_is_not_a_defect() -> None:
    """A new factory ships NO retirements. The skeleton under `TEMPLATE/docs/` is the
    example, and the example itself is never read — so absence reads as absence, not as
    a gate that cannot load its data."""
    entries, problems = read_retirements(REPO / "TEMPLATE")
    assert (entries, problems) == ([], []), (entries, problems)

def test_probe_a_malformed_retirement_file_fails_rather_than_raising(tmp_path: Path) -> None:
    """A declaration that cannot be READ is indistinguishable from no declaration, which
    is the vacuous-pass shape this repo forbids."""
    tree = synthetic_tree(
        tmp_path / "bad-retirements", invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"}
    )
    (tree / RETIREMENTS_PATH).write_text("{ not json", encoding="utf-8")
    entries, problems = read_retirements(tree)
    assert problems and "not valid JSON" in problems[0], problems

def test_probe_a_tree_with_no_object_database_skips_with_its_reason(
    tmp_path: Path,
) -> None:
    """The shape leg judged its population and the existence leg could NOT, so the run
    must say NOT RUN rather than print a clean verdict — and it must not report every
    token as unresolvable, which is the false-RED direction of the same defect."""
    tree = synthetic_tree(
        tmp_path / "no-object-db",
        rows=[
            _close(
                1,
                "2026-09-19T06:00:00Z",
                "Closed. Receipts taken at head=deadbeef985b0f1a6c8919c362a0a56ec7d0d42e.",
            )
        ],
        invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"},
    )
    status, reason, problems, _, checked, prints = evaluate(tree)
    assert (status, problems, checked) == ("skip", [], 0), (status, reason, problems)
    assert "not a git work tree" in reason, reason
    assert any("NOT RUN" in line for line in prints), prints

# --- probes: a close's receipts may live in a DECLARED SIBLING repo (#173) --------
#
# `n=620` closes service-board `#170` and declares `head=68beb20`, a REAL commit that
# lives in `/root/ai-antispam-outreach` and that this repository does not and should not
# carry. The row is TRUE and unrepairable (append-only ledger, pushed row), so the defect
# was in the READING. The two halves of the remedy are probed separately below: the
# DECLARED `head_repo=<label>` companion token, and the AUTO-CLASSIFICATION of a legacy
# bare row whose sha resolves only in a sibling.

def _sibling_repo(root: Path, name: str = "sib") -> tuple[Path, str]:
    """A REAL git repository under `root`, with one commit — `(path, its HEAD sha)`.

    Built rather than fabricated because the arm under test asks the OBJECT DATABASE,
    not a string: a fixture directory with no `.git` would make `_resolves` return False
    for every value and the probe would pass for the wrong reason.
    """
    sib = root / name
    sib.mkdir(parents=True, exist_ok=True)
    run = ["git", "-C", str(sib)]
    subprocess.run([*run, "init", "-q"], check=True, capture_output=True)
    subprocess.run(
        [
            *run,
            "-c", "user.email=probe@example.invalid",
            "-c", "user.name=probe",
            "commit", "-q", "--allow-empty", "-m", "sibling head",
        ],
        check=True,
        capture_output=True,
    )
    sha = subprocess.run(
        [*run, "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()
    assert _resolves(sha, sib), (sha, sib)
    assert not _resolves(sha, REPO), (
        "the sibling's head must NOT resolve here, or the foreign arm proves nothing"
    )
    return sib, sha

def test_probe_an_unknown_head_repo_label_FAILS_CLOSED(tmp_path: Path) -> None:
    """An unresolvable LABEL is indistinguishable from a row whose receipts live nowhere.

    The row below declares a revision that RESOLVES in this very repository, so the only
    thing that can condemn it is the label. That makes the check discriminating rather
    than incidental: drop the map lookup and the row passes clean — which is exactly what
    the neutered copy at the end of this probe is made to demonstrate.

    The label is not a repository name the map carries, and the message must name the
    TOKEN, the LABEL and the MAP PATH, so the author can repair the row from the failure
    alone.
    """
    row = _close(
        1,
        "2026-09-19T06:00:00Z",
        f"Closed. receipts at head={_resolvable_sha(REPO)} head_repo=ghost board=closed",
    )
    problems, checked, reason, prints = close_row_revision_existence_problems(
        [row], REPO, set(), {}
    )
    assert checked == 1 and reason is None and prints == [], (checked, reason, prints)
    assert problems, "an unknown head_repo label must FAIL CLOSED, not be passed over"
    assert "head_repo" in problems[0] and "ghost" in problems[0], problems
    assert REPO_MAP_REL in problems[0], problems

    # The refusal must be the MAP LOOKUP's, not an accident of the surrounding code.
    source = inspect.getsource(close_row_revision_existence_problems)
    assert "declared_repo(" in source and "not in repo_map" in source, source

    # AND THE NEUTER ARM: the same population is run through a COPY of this gate with
    # the unknown-label refusal deleted, and it must go CLEAN — so the green above is the
    # check's doing and not a property of the row. The copy is exec'd in memory; no file
    # on disk is touched.
    neutered = _neutered_existence_leg()
    clean, _, _, _ = neutered.close_row_revision_existence_problems([row], REPO, set(), {})
    assert clean == [], (
        "the neutered copy still condemned the row, so the unknown-label refusal is not "
        f"what the probe is measuring: {clean}"
    )

def _neutered_existence_leg():
    """The existence leg with its unknown-`head_repo` refusal REMOVED, built in memory.

    The mutation is deliberately narrow and asserted to have landed: the membership test
    becomes `if False:`, and the lookup it guarded falls back to this repository, so a row
    naming an undeclared label is judged as if it named none. Only the FUNCTION's own
    source is rewritten — this file IS the gate, so a whole-file replacement would hit the
    probe's own copy of the anchor — and it is exec'd against this module's globals, which
    is what the real function closes over.
    """
    import types

    source = inspect.getsource(close_row_revision_existence_problems)
    guard = "if declared_name not in repo_map:"
    lookup = "target = Path(repo_map[declared_name])"
    assert source.count(guard) == 1 and source.count(lookup) == 1, (
        "the source-mutation anchors moved; this probe no longer neuters what it claims"
    )
    mutated = source.replace(guard, "if False:").replace(
        lookup, "target = Path(repo_map.get(declared_name, repo))"
    )
    assert mutated != source, "the neuter changed nothing"
    module = types.ModuleType("close_row_revision_neutered")
    module.__dict__.update(globals())
    exec(compile(mutated, __file__, "exec"), module.__dict__)
    return module

def test_probe_a_declared_repo_whose_object_database_lacks_the_sha_FAILS(
    tmp_path: Path,
) -> None:
    """Naming a repository does not make a revision exist in it.

    The label IS declared and the repository IS real, so the only thing that can condemn
    the row is the object database: the sha is absent from the sibling, and the message
    must name the declared repository it was resolved against — otherwise a reader cannot
    tell "wrong repo" from "fabricated sha".
    """
    sib, _ = _sibling_repo(tmp_path)
    absent = _absent_sha(REPO)
    row = _close(
        1,
        "2026-09-19T06:00:00Z",
        f"Closed. receipts at head={absent} head_repo=sib board=closed",
    )
    problems, checked, reason, _ = close_row_revision_existence_problems(
        [row], REPO, set(), {"sib": str(sib)}
    )
    assert checked == 1 and reason is None, (checked, reason)
    assert problems, "a revision absent from its DECLARED repository must fail"
    assert absent in problems[0] and "does not resolve" in problems[0], problems
    assert str(sib) in problems[0], problems

def test_probe_a_declared_repo_whose_CHECKOUT_IS_ABSENT_is_PRINTED_not_judged(
    tmp_path: Path,
) -> None:
    """Naming a repository must not make a row STRICTLY WORSE than naming none (#177).

    The bare-`head=` arm already refuses to condemn a revision it could never read, and
    prints it as not-judged when the declared checkout is absent. The DECLARED arm
    originally reached its verdict without that guard, so `head_repo=<label>` produced a
    PROBLEM on every host lacking that checkout -- green on the factory host, red on every
    CI runner, which is #173 recreated one surface over and blocks the deploy path.

    The bound is stated so it is not oversold: while the checkout is absent this arm can
    only say "not judged here". A PRESENT checkout that lacks the sha still FAILS, and an
    UNKNOWN label still FAILS CLOSED -- both pinned by the tests above.
    """
    absent_map = {"sib": str(tmp_path / "declared-checkout-that-does-not-exist")}
    row = _close(
        1,
        "2026-09-19T06:00:00Z",
        "Closed. receipts at head=deadbeef head_repo=sib board=closed",
    )
    problems, checked, reason, prints = close_row_revision_existence_problems(
        [row], REPO, set(), absent_map
    )
    assert (problems, checked, reason) == ([], 1, None), (problems, checked, reason)
    assert _count_prefix(prints, FOREIGN_NAMESPACE_MARKER) == 1, prints
    assert "ABSENT" in prints[0] and "sib" in prints[0], prints

    # The OTHER direction on the same row: the checkout EXISTS but does not carry the
    # sha, so the row is judged and condemned. "Not judged" must not become a general
    # amnesty the moment a checkout happens to be missing.
    sib, _ = _sibling_repo(tmp_path)
    problems, _, _, prints = close_row_revision_existence_problems(
        [row], REPO, set(), {"sib": str(sib)}
    )
    assert problems and "does not resolve" in problems[0], problems
    assert prints == [], prints


def test_probe_a_legacy_bare_row_resolving_in_a_sibling_is_PRINTED_not_failed(
    tmp_path: Path,
) -> None:
    """The `n=620` shape: a TRUE row whose repair space is EMPTY, classified rather than
    condemned.

    The row declares NO `head_repo` — it was written before the token existed — and its
    sha resolves in a declared sibling and nowhere here. Failing it would be a false RED
    on a pushed, append-only row; dropping it silently would be the vacuous pass this
    repo forbids. So it is PRINTED under the SAME `foreign-namespace:` class the gate
    already uses for `n=95`, naming the sibling that DOES carry it, so the reader can
    check the claim instead of taking it.
    """
    sib, sha = _sibling_repo(tmp_path)
    row = _close(1, "2026-09-19T06:00:00Z", f"Closed. receipts at head={sha} board=closed")
    problems, checked, reason, prints = close_row_revision_existence_problems(
        [row], REPO, set(), {"sib": str(sib)}
    )
    assert (problems, checked, reason) == ([], 1, None), (problems, checked, reason)
    assert any(
        line.startswith(FOREIGN_NAMESPACE_MARKER) and "sib" in line for line in prints
    ), prints
    assert _count_prefix(prints, FOREIGN_NAMESPACE_MARKER) == 1, prints

    # The OTHER direction, on the same population: with no map the row resolves NOWHERE
    # and fails as it always did. Auto-classification must not become a general amnesty.
    problems, _, _, prints = close_row_revision_existence_problems([row], REPO, set(), {})
    assert problems and "does not resolve" in problems[0], problems
    assert prints == [], prints

def test_probe_a_bare_row_whose_declared_sibling_checkout_is_ABSENT_is_PRINTED_not_judged(
    tmp_path: Path,
) -> None:
    """A checkout that is not present cannot condemn a revision it was never able to read.

    CI runners carry no sibling checkout, so a `sibling is None` failure here would
    recreate #173 one surface over: green on the host (the checkout is there), red in CI
    (it is not), deploys blocked either way. So an ABSENT declared sibling PRINTS the row
    as not-judged. It is never a silent PASS -- a pass would be the vacuous shape this
    repo forbids -- and never a FAIL, which would condemn the row on an absent instrument.

    The bound is stated so it is not oversold: while the checkout is absent this arm can
    only say "not judged here". The STRICT `head_repo=` form still fails closed on an
    undeclared label, and a present checkout still fails a fabricated sha.
    """
    row = _close(
        1, "2026-09-19T06:00:00Z", "Closed. receipts at head=deadbeef board=closed"
    )
    absent_map = {"sib": str(tmp_path / "checkout-that-does-not-exist")}
    problems, checked, reason, prints = close_row_revision_existence_problems(
        [row], REPO, set(), absent_map
    )
    assert (problems, checked, reason) == ([], 1, None), (problems, checked, reason)
    assert _count_prefix(prints, FOREIGN_NAMESPACE_MARKER) == 1, prints
    assert "ABSENT" in prints[0] and "sib" in prints[0], prints

    # The OTHER direction on the same row: with NO map declared at all there is no absent
    # checkout to excuse it, so it fails as it always did. "Not judged" must not decay
    # into a general amnesty for a factory that declares nothing.
    problems, _, _, prints = close_row_revision_existence_problems([row], REPO, set(), {})
    assert problems and "does not resolve" in problems[0], problems
    assert prints == [], prints

def test_probe_a_bare_row_resolving_HERE_still_passes_with_a_map_declared(
    tmp_path: Path,
) -> None:
    """The sibling arm must not tax the ordinary row: a factory that declares a map still
    judges its own revisions against its OWN object database first."""
    _sib, _ = _sibling_repo(tmp_path)
    row = _close(
        1,
        "2026-09-19T06:00:00Z",
        f"Closed. receipts at head={_resolvable_sha(REPO)} board=closed",
    )
    assert close_row_revision_existence_problems(
        [row], REPO, set(), {"sib": str(tmp_path / "sib")}
    ) == ([], 1, None, [])

def test_probe_an_absent_repo_map_is_not_a_defect_but_a_MALFORMED_one_is(
    tmp_path: Path,
) -> None:
    """Absence is the shipped state; a file that exists and cannot be read is a DEFECT.

    A factory that declares no sibling is legitimate, so the map is OPTIONAL. But a map
    that quietly fails to load reads exactly like no map at all, and would silently drop
    the cross-repo arm — the vacuous-pass shape this repo forbids — so it FAILS.
    """
    assert load_repo_map(tmp_path / "nope.json") == ({}, [])

    for body in ("{ not json", json.dumps({"repos": []})):
        bad = tmp_path / f"bad-{abs(hash(body))}.json"
        bad.write_text(body, encoding="utf-8")
        found, problems = load_repo_map(bad)
        assert found == {} and problems, (body, found, problems)
        assert REPO_MAP_REL in problems[0], problems

    # And through the gate's own entry point, so the leg is proven WIRED and not merely
    # present: a synthetic tree whose map is unreadable FAILS rather than skipping.
    tree = synthetic_tree(
        tmp_path / "bad-map",
        rows=[
            _close(
                1,
                "2026-09-19T06:00:00Z",
                "Closed. receipts at head=deadbeef985b0f1a6c8919c362a0a56ec7d0d42e.",
            )
        ],
        invariants={INVARIANT_KEY: "2026-09-19T05:00:00Z"},
    )
    (tree / REPO_MAP_REL).write_text("{ not json", encoding="utf-8")
    status, _, problems, _, _, _ = evaluate(tree)
    assert status == "fail" and problems, (status, problems)
    assert REPO_MAP_REL in problems[0], problems

def main() -> int:
    """Script form: the same verdict, with the skip reason on STDOUT rather than in a
    pytest short summary — so a reader of the run sees WHY nothing was judged."""
    status, reason, problems, excused, checked, prints = evaluate(REPO)
    if status == "skip":
        print(f"close-row revision gate: SKIP — {reason}")
        return 0
    if status == "fail":
        print("close-row revision gate FAILED:", file=sys.stderr)
        for line in problems:
            print(f"  {line}", file=sys.stderr)
        return 1
    # The window's rows are PRINTED, not merely counted (#190): an excused run must never
    # be readable as one that examined nothing, and the pre-boundary population is counted
    # rather than listed so the line a reader meets stays short.
    prose_excused = [e for e in excused if e.startswith(PROSE_EXCUSED_MARKER)]
    for line in prose_excused:
        print(f"  excused: {line}")
    for line in prints:
        print(f"  {line}")
    print(
        f"close-row revision gate: clean — {checked} post-boundary close row(s) declared "
        f"a revision IN THE CANONICAL RUN and every one RESOLVES; "
        f"{_count_prefix(prints, RETIRED_PRINT_MARKER)} retired by declaration; "
        f"{_count_prefix(prints, FOREIGN_NAMESPACE_MARKER)} foreign-namespace "
        f"(existence leg not applicable -- receipts in another repository); "
        f"{len(excused) - len(prose_excused)} excused (pre-boundary); "
        f"{len(prose_excused)} excused by the run-read boundary ({RUN_READ_KEY}) and "
        f"named above"
    )
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
