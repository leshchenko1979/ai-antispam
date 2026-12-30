"""#186 — the mid-grace reminder ladder for the leave-bound no-rights class.

Until this existed, the ONLY admin contact for a group the bot cannot moderate
was the add-time DM; the next message was the leave notice, which fires AFTER
`perform_complete_group_cleanup` → `cleanup_group_data` hard-deleted
`approved_members` and `group_administrators`. Measured on #184: a paying admin
(632★) with a deadline 7 days out and zero mid-grace contact.

The ladder mirrors the depletion one (`low_balance.check_depletion_timeline`):
two rungs, one-shot by marker columns on the row, config-gated. The rungs are
AT-LEAST, not windows, so a skipped daily run cannot lose a warning; the FINAL
rung is checked first so a group first seen late gets the urgent message only.

Assertions about markers and rows run against the real DB fixtures — a mock
would only restate the code under test.
"""

import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

from app.background_jobs.no_rights import notify_no_rights_grace_reminders
from app.database.group_operations import clear_no_rights_detected_at

GROUP = -1001846673305  # the issue's worked example («Земля со Светланой Федоровой Chat»)
PAYER = 6320000001  # the paying admin
OTHER = 6320000002
BOT_ID = 999


def _bot_user() -> types.User:
    return types.User(id=BOT_ID, is_bot=True, first_name="bot")


def _real_administrator() -> types.ChatMemberAdministrator:
    """A real aiogram administrator, so the isinstance branch is production's."""
    return types.ChatMemberAdministrator(
        user=_bot_user(),
        can_be_edited=False,
        is_anonymous=False,
        can_manage_chat=True,
        can_delete_messages=True,
        can_manage_video_chats=True,
        can_restrict_members=True,
        can_promote_members=False,
        can_change_info=True,
        can_invite_users=True,
        can_post_stories=False,
        can_edit_stories=False,
        can_delete_stories=False,
    )


def _stamp(days_ago: float) -> str:
    """A clock stamp SQLite's `datetime()` parses (no offset suffix)."""
    return (datetime.now(UTC) - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")


async def _seed(
    clean_db,
    *,
    clock_days_ago: float = 2,
    admins: list[tuple[int, bool]] = ((PAYER, True),),
) -> None:
    async with clean_db.acquire() as conn:
        await conn.execute(
            "INSERT INTO groups (group_id, title, status, moderation_enabled, "
            "no_rights_detected_at) VALUES ($1, 'Земля со Светланой Федоровой Chat', "
            "'active', 1, $2)",
            GROUP,
            _stamp(clock_days_ago),
        )
        for admin_id, is_active in admins:
            await conn.execute(
                "INSERT INTO administrators (admin_id, is_active, language_code) "
                "VALUES ($1, $2, 'en')",
                admin_id,
                1 if is_active else 0,
            )
            await conn.execute(
                "INSERT INTO group_administrators (group_id, admin_id) "
                "VALUES ($1, $2)",
                GROUP,
                admin_id,
            )


async def _row(clean_db):
    async with clean_db.acquire() as conn:
        return await conn.fetchrow(
            "SELECT no_rights_detected_at, no_rights_day_1_warned_at, "
            "no_rights_day_6_warned_at FROM groups WHERE group_id = $1",
            GROUP,
        )


def _bot_mock(*, member=None):
    bot = MagicMock()
    bot.me = AsyncMock(return_value=MagicMock(id=BOT_ID, username="test_bot"))
    # Plain member by default: not an administrator, so the ladder applies.
    bot.get_chat_member = AsyncMock(
        return_value=member if member is not None else MagicMock()
    )
    return bot


def _config(**overrides):
    billing = {
        "no_rights_grace_days": 7,
        "no_rights_warn_day_after": True,
        "no_rights_warn_day_before": True,
    }
    billing.update(overrides)
    return {"billing": billing}


# --- rung 1: day-1 fires exactly once per clock -----------------------------


@pytest.mark.asyncio
async def test_day_1_reminder_fires_once(patched_db_conn, clean_db):
    """First run DMs the roster and stamps the marker; second run DMs nobody."""
    await _seed(clean_db, clock_days_ago=2)

    with (
        patch(
            "app.background_jobs.no_rights.load_config",
            return_value=_config(),
        ),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

        assert mock_send.await_count == 1
        assert mock_send.await_args.args[0] == PAYER
        assert mock_send.await_args.kwargs["log_context"] == "no-rights reminder"

        row = await _row(clean_db)
        assert row["no_rights_day_1_warned_at"] is not None
        # The final rung is a different marker and must still be unspent.
        assert row["no_rights_day_6_warned_at"] is None

        # Second run: the marker is on the row, so nothing goes out.
        await notify_no_rights_grace_reminders()

    assert mock_send.await_count == 1


@pytest.mark.asyncio
async def test_day_1_reminder_is_greppable_and_names_the_deadline(
    patched_db_conn, clean_db, caplog
):
    """The operator line must name the group, the deadline and the rung."""
    await _seed(clean_db, clock_days_ago=2)
    detected = datetime.strptime(_stamp(2), "%Y-%m-%d %H:%M:%S")

    with (
        patch("app.background_jobs.no_rights.load_config", return_value=_config()),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ),
        caplog.at_level(logging.INFO, logger="app.background_jobs.no_rights"),
    ):
        await notify_no_rights_grace_reminders()

    deadline = (detected + timedelta(days=7)).strftime("%d.%m.%Y")
    assert any(
        "no-rights day-1 reminder" in r.getMessage()
        and str(GROUP) in r.getMessage()
        and deadline in r.getMessage()
        for r in caplog.records
    ), [r.getMessage() for r in caplog.records]


# --- the final rung pre-empts the day-1 rung --------------------------------


@pytest.mark.asyncio
async def test_final_rung_preempts_day_1(patched_db_conn, clean_db):
    """A group first seen at day grace-1 gets the FINAL message only."""
    await _seed(clean_db, clock_days_ago=6.5)

    with (
        patch("app.background_jobs.no_rights.load_config", return_value=_config()),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

        # One message, not two: the rungs are `if / elif`, final first.
        assert mock_send.await_count == 1
        text = mock_send.await_args.args[1]
        assert "Last warning" in text
        assert "leave" in text.lower()

        row = await _row(clean_db)
        assert row["no_rights_day_6_warned_at"] is not None
        # Pre-emption means the day-1 rung was never spent.
        assert row["no_rights_day_1_warned_at"] is None

        await notify_no_rights_grace_reminders()

    assert mock_send.await_count == 1


# --- the two silent populations ---------------------------------------------


@pytest.mark.asyncio
async def test_orphaned_group_gets_no_dm(patched_db_conn, clean_db):
    """#161: no live human admin → silent, and no marker burned."""
    await _seed(clean_db, clock_days_ago=2, admins=[(PAYER, False)])

    with (
        patch("app.background_jobs.no_rights.load_config", return_value=_config()),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

    mock_send.assert_not_awaited()
    row = await _row(clean_db)
    assert row["no_rights_day_1_warned_at"] is None
    assert row["no_rights_day_6_warned_at"] is None


@pytest.mark.asyncio
async def test_degraded_administrator_gets_no_dm(patched_db_conn, clean_db):
    """#144: the bot is still an administrator → held, never left, no deadline."""
    await _seed(clean_db, clock_days_ago=2)

    with (
        patch("app.background_jobs.no_rights.load_config", return_value=_config()),
        patch(
            "app.background_jobs.no_rights.bot",
            _bot_mock(member=_real_administrator()),
        ),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

    mock_send.assert_not_awaited()
    row = await _row(clean_db)
    assert row["no_rights_day_1_warned_at"] is None


@pytest.mark.asyncio
async def test_inactive_admin_is_skipped(patched_db_conn, clean_db):
    """An admin who blocked the bot (is_active=false) is not a recipient."""
    await _seed(
        clean_db,
        clock_days_ago=2,
        admins=[(PAYER, True), (OTHER, False)],
    )

    with (
        patch("app.background_jobs.no_rights.load_config", return_value=_config()),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

    assert [c.args[0] for c in mock_send.await_args_list] == [PAYER]


# --- a total delivery failure must retry ------------------------------------


@pytest.mark.asyncio
async def test_total_delivery_failure_leaves_the_marker_unset(patched_db_conn, clean_db):
    """No DM reached a human → the rung is not spent, next run retries."""
    await _seed(clean_db, clock_days_ago=2)

    with (
        patch("app.background_jobs.no_rights.load_config", return_value=_config()),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=False,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

        assert mock_send.await_count == 1
        row = await _row(clean_db)
        assert row["no_rights_day_1_warned_at"] is None


# --- config gates -----------------------------------------------------------


@pytest.mark.asyncio
async def test_day_1_rung_gated_off_sends_nothing(patched_db_conn, clean_db):
    await _seed(clean_db, clock_days_ago=2)

    with (
        patch(
            "app.background_jobs.no_rights.load_config",
            return_value=_config(no_rights_warn_day_after=False),
        ),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

    mock_send.assert_not_awaited()
    assert (await _row(clean_db))["no_rights_day_1_warned_at"] is None


@pytest.mark.asyncio
async def test_final_rung_gated_off_sends_nothing(patched_db_conn, clean_db):
    """Gate off → the final window uses NO rung (and burns no marker).

    `no_rights_warn_day_before=false` must silence the final window entirely,
    not fall through to the day-1 copy one day short of the leave.
    """
    await _seed(clean_db, clock_days_ago=6.5)

    with (
        patch(
            "app.background_jobs.no_rights.load_config",
            return_value=_config(no_rights_warn_day_before=False),
        ),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()

    mock_send.assert_not_awaited()
    row = await _row(clean_db)
    assert row["no_rights_day_6_warned_at"] is None
    assert row["no_rights_day_1_warned_at"] is None


# --- clearing the clock clears the ladder -----------------------------------


@pytest.mark.asyncio
async def test_clear_no_rights_detected_at_nulls_both_markers(
    patched_db_conn, clean_db
):
    """A re-detection after a repair must start a FRESH ladder."""
    await _seed(clean_db, clock_days_ago=2)
    async with clean_db.acquire() as conn:
        await conn.execute(
            "UPDATE groups SET no_rights_day_1_warned_at = '2026-12-01 00:00:00', "
            "no_rights_day_6_warned_at = '2026-12-02 00:00:00' WHERE group_id = $1",
            GROUP,
        )

    await clear_no_rights_detected_at(GROUP)

    row = await _row(clean_db)
    assert row["no_rights_detected_at"] is None
    assert row["no_rights_day_1_warned_at"] is None
    assert row["no_rights_day_6_warned_at"] is None


@pytest.mark.asyncio
async def test_fresh_ladder_after_re_detection(patched_db_conn, clean_db):
    """End-to-end of the load-bearing clear: clear the clock, re-stamp, re-fire."""
    await _seed(clean_db, clock_days_ago=2)

    with (
        patch("app.background_jobs.no_rights.load_config", return_value=_config()),
        patch("app.background_jobs.no_rights.bot", _bot_mock()),
        patch(
            "app.background_jobs.no_rights.send_admin_dm",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_send,
    ):
        await notify_no_rights_grace_reminders()
        assert mock_send.await_count == 1

        # Rights restored → the clock and both markers are cleared.
        await clear_no_rights_detected_at(GROUP)
        # Later the repair is undone and the sweep re-stamps the clock.
        async with clean_db.acquire() as conn:
            # $N must ascend in text order: the SQLite adapter rewrites each
            # placeholder into its own `?` in that order.
            await conn.execute(
                "UPDATE groups SET no_rights_detected_at = $1 WHERE group_id = $2",
                _stamp(2),
                GROUP,
            )

        await notify_no_rights_grace_reminders()

    # The second clock gets its own day-1 reminder.
    assert mock_send.await_count == 2


# --- the population query itself -------------------------------------------


@pytest.mark.asyncio
async def test_grace_population_excludes_past_grace_and_paused(patched_db_conn, clean_db):
    """`get_groups_in_no_rights_grace` is the exact complement of the leave query."""
    from app.database.group_operations import (
        get_groups_in_no_rights_grace,
        get_groups_with_no_rights_past_grace,
    )

    in_grace, past_grace, paused, fresh = -1001860011, -1001860012, -1001860013, -1001860014
    async with clean_db.acquire() as conn:
        await conn.execute(
            "INSERT INTO groups (group_id, title, status, no_rights_detected_at) "
            "VALUES ($1, 'in grace', 'active', $2), "
            "($3, 'past grace', 'active', $4), "
            "($5, 'paused', 'paused', $6), "
            "($7, 'fresh', 'active', $8)",
            in_grace,
            _stamp(2),
            past_grace,
            _stamp(9),
            paused,
            _stamp(2),
            fresh,
            _stamp(0.2),
        )

    rows = await get_groups_in_no_rights_grace(7)
    assert [r["group_id"] for r in rows] == [fresh, in_grace]
    # The leave job's query and this one partition the clocked active set.
    assert await get_groups_with_no_rights_past_grace(7) == [past_grace]


# --- wiring: before the leave, and a raise cannot stop the leave ------------


@pytest.mark.asyncio
async def test_daily_bundle_runs_reminders_before_the_leave():
    """The ladder runs immediately BEFORE the leave, in its own try/except."""
    from app.background_jobs import scheduled_tasks as st

    order: list[str] = []

    async def _remind():
        order.append("remind")
        raise RuntimeError("reminder blew up")

    async def _leave():
        order.append("leave")

    with (
        patch.object(st, "notify_no_rights_grace_reminders", _remind),
        patch.object(st, "leave_no_rights_groups", _leave),
        patch.object(st, "run_low_balance_checks", AsyncMock()),
        patch.object(st, "cleanup_old_lookup_entries", AsyncMock()),
        patch.object(st, "cleanup_old_message_history", AsyncMock()),
        patch.object(st, "cleanup_pending_spam_examples", AsyncMock()),
        patch.object(st, "cleanup_old_verdicts", AsyncMock()),
        patch.object(st, "heal_bare_group_rows", AsyncMock()),
        patch.object(st, "sweep_group_administrators", AsyncMock(return_value={})),
        patch.object(st, "notify_degraded_admin_rights", AsyncMock()),
        patch.object(st, "check_moderated_groups_without_bot_rights", AsyncMock()),
        patch.object(st, "check_unmoderated_paid_groups", AsyncMock()),
    ):
        await st.run_scheduled_jobs()

    # Order AND resilience: a reminder that raises must not stop the leave.
    assert order == ["remind", "leave"]
