"""#186 — the no-rights reminder columns must be created by the BOOT path.

The defect: `create_schema()` is called by nobody in the running app and
`src/migrations/migrate.py` is manual-invocation only, so a deploy on a DB that
predates #186 leaves `groups.no_rights_day_1_warned_at` /
`no_rights_day_6_warned_at` absent. `get_groups_in_no_rights_grace` then SELECTs
columns that do not exist, asyncpg raises UndefinedColumn, and the try/except in
`run_scheduled_jobs` logs it once per run — the reminder ladder silently dead.

The fix follows the established convention (verdict store, trust store): a
per-table idempotent ensure function, registered as an aiohttp startup hook.
These tests pin all three legs: the DDL issues both ALTERs, the hook is
REGISTERED on the app, and the call is idempotent.
"""

import ast
from pathlib import Path

import aiosqlite
import pytest

from app.database.database_schema import (
    NO_RIGHTS_REMINDER_DDL,
    ensure_no_rights_reminder_columns,
)
from tests.conftest import SQLiteConnectionAdapter

MAIN_PY = Path(__file__).resolve().parents[2] / "src" / "app" / "main.py"

# The production shape before #186: `no_rights_detected_at` is present (it
# predates the ladder), the two ladder markers are not.
LEGACY_GROUPS_DDL = """
CREATE TABLE groups (
    group_id INTEGER PRIMARY KEY,
    title TEXT,
    username TEXT,
    moderation_enabled BOOLEAN DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    no_rights_detected_at TIMESTAMP
)
"""

REMINDER_COLUMNS = ("no_rights_day_1_warned_at", "no_rights_day_6_warned_at")


class _RecordingConn:
    """Wraps the SQLite adapter and records every statement it was given."""

    def __init__(self, inner):
        self._inner = inner
        self.executed: list[str] = []

    async def execute(self, query, *args):
        self.executed.append(query)
        return await self._inner.execute(query, *args)

    def __getattr__(self, name):
        return getattr(self._inner, name)


async def _legacy_conn():
    raw = await aiosqlite.connect(":memory:")
    conn = SQLiteConnectionAdapter(raw)
    await conn.execute(LEGACY_GROUPS_DDL)
    return raw, conn


async def _columns(conn, table: str = "groups") -> set[str]:
    rows = await conn.fetch(f"PRAGMA table_info({table})")
    return {row[1] for row in rows}


@pytest.mark.asyncio
async def test_ensure_issues_both_alters():
    """Both ladder columns are added, one ALTER per column."""
    raw, conn = await _legacy_conn()
    try:
        recorder = _RecordingConn(conn)

        await ensure_no_rights_reminder_columns(recorder)

        assert len(recorder.executed) == 2
        for statement, column in zip(recorder.executed, REMINDER_COLUMNS, strict=True):
            assert "ALTER TABLE groups" in statement
            assert "ADD COLUMN IF NOT EXISTS" in statement
            assert column in statement
            assert "TIMESTAMPTZ" in statement

        assert set(REMINDER_COLUMNS) <= await _columns(conn)
        # The pre-existing clock column is untouched by this helper.
        assert "no_rights_detected_at" in await _columns(conn)
    finally:
        await raw.close()


@pytest.mark.asyncio
async def test_ensure_is_idempotent():
    """A second call does not raise and leaves the columns present.

    The hook runs on EVERY boot, so on an already-migrated DB the statements
    must be no-ops.
    """
    raw, conn = await _legacy_conn()
    try:
        await ensure_no_rights_reminder_columns(conn)
        await ensure_no_rights_reminder_columns(conn)

        cols = await _columns(conn)
        for column in REMINDER_COLUMNS:
            assert column in cols, column
    finally:
        await raw.close()


@pytest.mark.asyncio
async def test_the_grace_query_needs_exactly_these_columns():
    """Positive control: without the ALTERs, the ladder's query fails.

    This is the failure the boot hook prevents. Run against the legacy shape the
    query raises; after the ensure it succeeds. Without this pair the two tests
    above could pass over a column nothing reads.
    """
    from app.database import group_operations

    raw, conn = await _legacy_conn()
    try:
        with pytest.raises(Exception) as pre:
            await conn.fetch(
                "SELECT group_id, no_rights_detected_at, "
                "no_rights_day_1_warned_at, no_rights_day_6_warned_at "
                "FROM groups WHERE no_rights_detected_at IS NOT NULL"
            )
        assert "no_rights_day_1_warned_at" in str(pre.value)

        await ensure_no_rights_reminder_columns(conn)

        rows = await conn.fetch(
            "SELECT group_id, no_rights_detected_at, "
            "no_rights_day_1_warned_at, no_rights_day_6_warned_at "
            "FROM groups WHERE no_rights_detected_at IS NOT NULL"
        )
        assert rows == []
        # group_operations is the real reader; the columns it names are the ones
        # this file's DDL adds (guards a rename on either side).
        source = (Path(group_operations.__file__)).read_text(encoding="utf-8")
        for column in REMINDER_COLUMNS:
            assert column in source, column
    finally:
        await raw.close()


def test_ddl_is_one_clause_per_statement():
    """A single ALTER with two ADD COLUMN clauses is rejected by SQLite.

    The test adapter's IF-NOT-EXISTS emulation also rewrites one clause per
    statement, so a combined ALTER would break the offline migration path.
    """
    assert len(NO_RIGHTS_REMINDER_DDL) == len(REMINDER_COLUMNS)
    for statement in NO_RIGHTS_REMINDER_DDL:
        assert statement.count("ADD COLUMN") == 1, statement


def test_startup_hook_is_registered_on_the_app():
    """The hook must be REGISTERED — a function nobody appends is dead code.

    The same defect that hid #167's session retry: the mechanism existed, had
    tests, and was never wired into production. This imports `main` (the suite
    sets BOT_TOKEN) and reads the real app's startup hook list.
    """
    from src.app.main import _on_startup_ensure_no_rights_reminder_columns, app

    assert _on_startup_ensure_no_rights_reminder_columns in app.on_startup, (
        "the no-rights reminder column hook is not registered on app.on_startup"
    )


def test_startup_hook_calls_the_ensure_and_never_raises():
    """Static check on main.py: the hook calls the ensure and swallows errors.

    AST rather than a live startup so the test needs no database; the shape
    asserted is the one the verdict/trust hooks use (try/except, return).
    """
    tree = ast.parse(MAIN_PY.read_text(encoding="utf-8"))

    hook = None
    for node in ast.walk(tree):
        if isinstance(node, ast.AsyncFunctionDef) and node.name == (
            "_on_startup_ensure_no_rights_reminder_columns"
        ):
            hook = node
            break

    assert hook is not None, "hook not found in main.py"

    called = [
        n.func.id
        for n in ast.walk(hook)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    ]
    assert "ensure_no_rights_reminder_columns" in called
    assert "get_pool" in called
    assert any(isinstance(n, ast.Try) for n in ast.walk(hook)), (
        "hook has no try/except — a failing ensure must not abort startup"
    )
