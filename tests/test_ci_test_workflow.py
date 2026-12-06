"""Meta-test: a CI trigger must cover the population the suite READS, not only what it builds.

Origin: board #176. `deploy.yml` is the only workflow that ran pytest, and its
`on.push.paths` filter named the BUILD inputs (`src/**`, `scripts/**`, `Dockerfile`,
`uv.lock`, …). Nothing in that list is a path the suite reads, so a commit touching
only `tests/**` or `tools/**` matched no workflow and ran no CI. Measured over twelve
consecutive commits (`993b61a..origin/main`) landing after a red: zero runs, paths
`tests/test_close_row_revision.py`, `tests/test_ledger.py`, `tools/field_predicate.py`,
`tools/hygiene.py`, `tools/ledger.py`, `docs/ledger-repos.json`,
`evidence/ledger.jsonl`, `evidence/scores/2026-12-06-self-audit.md`,
`registry/kit-exemptions.json`.

`.github/workflows/test.yml` is the fix, and it is a PARTITION of the trigger surface
with `deploy.yml` rather than a duplicate: the build inputs keep their build+deploy
workflow, and the population the suite reads gets one that runs the suite only. So a
tests-only push is verified without rebuilding the image or restarting production.

This file is what keeps the fix from being narrowed away. It reads the YAML rather than
the prose, because a comment promising coverage is exactly what the defect looked like.
Four properties, each failing with the file name and the missing element:

  1. some workflow OTHER than `deploy.yml` runs pytest;
  2. its `push` trigger `paths` covers `tests/**` and `tools/**` — a SUBSET check over
     the parsed list, never a comparison of the whole list, so adding a path is not a
     red while dropping one is;
  3. its `env.BOT_TOKEN` is byte-identical to `deploy.yml`'s — a drift guard, because
     that literal now lives in two files and `tests/test_fixture_identity_collision.py`
     only keeps its meaning while both carry the same actor identity (aiogram derives
     `bot.id` from the token's numeric prefix);
  4. its checkout step uses `fetch-depth: 0` — at depth 1 every ledger row naming an
     ancestor commit reads as ABSENT and `tests/test_close_row_revision.py` reds on
     valid rows (rows n=76/79/82/88, measured).

Run:  python3 -m pytest tests/test_ci_test_workflow.py -q
Exit: 0 the coverage holds, 1 it was narrowed.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
WORKFLOWS = REPO / ".github" / "workflows"
DEPLOY = "deploy.yml"

# The population the suite READS. A workflow's trigger must cover both; the close
# condition for #176 names exactly these two.
REQUIRED_PATHS = ("tests/**", "tools/**")


def load_workflows(root: Path = WORKFLOWS) -> dict[str, dict]:
    """Every workflow in `root`, keyed by file name. Parsed, never string-matched."""
    assert root.is_dir(), f"{root} is not a directory — there is no workflow population"
    docs: dict[str, dict] = {}
    for path in sorted(list(root.glob("*.yml")) + list(root.glob("*.yaml"))):
        docs[path.name] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    assert docs, f"no workflow files under {root}"
    return docs


def trigger(doc: dict) -> dict:
    """The workflow's `on:` mapping.

    pyyaml resolves the bare key `on` to the BOOLEAN True under YAML 1.1, so a lookup
    by the string alone finds nothing and every workflow would read as triggerless.
    """
    found = doc.get("on", doc.get(True))
    return found if isinstance(found, dict) else {}


def pytest_steps(doc: dict) -> list[str]:
    """The `run:` commands of this workflow that invoke pytest."""
    commands: list[str] = []
    for job in (doc.get("jobs") or {}).values():
        for step in (job or {}).get("steps") or []:
            run = (step or {}).get("run")
            if isinstance(run, str) and "pytest" in run:
                commands.append(run)
    return commands


def covers(paths: list[str], required: tuple[str, ...] = REQUIRED_PATHS) -> list[str]:
    """The required patterns this `paths` list is missing. PURE, so it can be bitten."""
    return [p for p in required if p not in paths]


def test_deploy_is_in_the_pytest_population() -> None:
    """Non-vacuity: the detector must see the workflow that provably runs pytest.

    Without this, a detector that found pytest in NO workflow would report the same
    result as a tree where the fix is complete.
    """
    docs = load_workflows()
    assert DEPLOY in docs, f"{DEPLOY} is missing from {WORKFLOWS}"
    assert pytest_steps(docs[DEPLOY]), f"{DEPLOY} runs no pytest — the detector is blind"


def test_a_workflow_other_than_deploy_runs_pytest() -> None:
    """#176 leg 1: the suite is reachable from a push that touches no build input."""
    docs = load_workflows()
    others = sorted(
        name for name, doc in docs.items() if name != DEPLOY and pytest_steps(doc)
    )
    assert others, (
        f"no workflow under {WORKFLOWS} other than {DEPLOY} runs pytest — a commit "
        "touching only tests/** or tools/** would run no CI at all (#176)"
    )


def test_the_test_workflow_trigger_covers_the_suite_population() -> None:
    """#176 leg 2: the trigger covers `tests/**` and `tools/**`.

    A SUBSET check: adding a path to the filter is not a red, dropping one is.
    """
    docs = load_workflows()
    others = sorted(
        name for name, doc in docs.items() if name != DEPLOY and pytest_steps(doc)
    )
    assert others, "no non-deploy pytest workflow to check (see the leg above)"

    uncovered: dict[str, list[str]] = {}
    for name in others:
        push = trigger(docs[name]).get("push")
        paths = (push or {}).get("paths") if isinstance(push, dict) else None
        if not isinstance(paths, list):
            uncovered[name] = list(REQUIRED_PATHS)
            continue
        missing = covers([str(p) for p in paths])
        if missing:
            uncovered[name] = missing

    assert len(uncovered) < len(others), (
        f"every workflow that runs pytest ({others}) has a `push.paths` filter that "
        f"excludes the population the suite reads: {uncovered}"
    )


def test_the_test_workflow_dummy_token_matches_deploy() -> None:
    """#176 leg 3: one dummy token, two files, no drift.

    The numeric prefix of `BOT_TOKEN` IS `bot.id` under CI. Both workflows must carry
    the same value or `tests/test_fixture_identity_collision.py` guards only one of them.
    """
    docs = load_workflows()
    deploy_token = (docs.get(DEPLOY) or {}).get("env", {}).get("BOT_TOKEN")
    assert deploy_token, f"{DEPLOY} declares no env.BOT_TOKEN"

    others = sorted(
        name for name, doc in docs.items() if name != DEPLOY and pytest_steps(doc)
    )
    assert others, "no non-deploy pytest workflow to check (see leg 1)"

    for name in others:
        token = (docs[name].get("env") or {}).get("BOT_TOKEN")
        assert token == deploy_token, (
            f"{name} declares env.BOT_TOKEN={token!r}, but {DEPLOY} declares "
            f"{deploy_token!r} — the CI actor identity must be the same in both, or "
            "the identity-collision guard covers only one workflow (#152, #176)"
        )


def test_the_test_workflow_checkout_has_full_history() -> None:
    """#176 leg 4: `fetch-depth: 0`, or ledger rows naming ancestors read as ABSENT."""
    docs = load_workflows()
    others = sorted(
        name for name, doc in docs.items() if name != DEPLOY and pytest_steps(doc)
    )
    assert others, "no non-deploy pytest workflow to check (see leg 1)"

    for name in others:
        checkouts = [
            step
            for job in (docs[name].get("jobs") or {}).values()
            for step in (job or {}).get("steps") or []
            if str((step or {}).get("uses", "")).startswith("actions/checkout")
        ]
        assert checkouts, f"{name} has no actions/checkout step"
        for step in checkouts:
            depth = (step.get("with") or {}).get("fetch-depth")
            assert str(depth) == "0", (
                f"{name}'s checkout uses fetch-depth={depth!r}; it must be 0, or "
                "tests/test_close_row_revision.py reads valid ledger rows as ABSENT"
            )


@pytest.mark.parametrize(
    ("paths", "expected"),
    [
        (["tests/**", "tools/**", "docs/**"], []),
        (["tools/**", "docs/**"], ["tests/**"]),
        (["tests/**"], ["tools/**"]),
        ([], ["tests/**", "tools/**"]),
    ],
)
def test_the_coverage_predicate_bites(paths: list[str], expected: list[str]) -> None:
    """Bite proof: a narrowed filter is reported, and a widened one is not."""
    assert covers(paths) == expected
