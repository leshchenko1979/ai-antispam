"""#166 — mark_as_not_spam must isolate its four legs.

The bug: `asyncio.TaskGroup` is all-or-nothing. A single transient
`ConnectionResetError` on the unban leg cancelled the sibling notification edit
and re-raised as an `ExceptionGroup`, so the handler took its error path and told
the admin the operation had failed — for an operation that had actually succeeded
(Telegram processed the unban before the connection died, and both DB legs had
already completed).

Each test below is written to FAIL on the old TaskGroup code, not merely to pass
on the new code:

* `test_unban_failure_does_not_sink_the_other_legs` — on the old code the
  exception escaped the `async with`, so the result was
  `callback_error_marking_not_spam` and the edit never ran.
* `test_notification_states_failure_when_unban_failed` — on the old code the
  green "✅" toast was answered BEFORE any work was attempted, so a failed unban
  still produced a ✅.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.types import CallbackQuery, Chat, Message, User

from src.app.handlers.callback_handlers import handle_spam_ignore_callback


def _make_callback() -> AsyncMock:
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "mark_as_not_spam:42"
    callback.from_user = User(id=999, is_bot=False, first_name="Admin")
    callback.message = AsyncMock(spec=Message)
    callback.message.chat = Chat(id=456, type="supergroup")
    callback.message.message_id = 111
    callback.message.text = "Spam message content"
    callback.message.html_text = None
    # Explicit AsyncMock: under `spec=CallbackQuery` the auto-specced child is a
    # plain MagicMock, so `await_count` would not be a counter.
    callback.answer = AsyncMock()
    return callback


def _patches(row: dict | None, *, unban_side_effect=None, add_member_side_effect=None):
    """Patch the handler's collaborators; return (contextmanager, mock_bot)."""
    mock_bot = MagicMock()
    mock_bot.unban_chat_member = AsyncMock(side_effect=unban_side_effect)
    mock_bot.unban_chat_sender_chat = AsyncMock(side_effect=unban_side_effect)
    mock_bot.edit_message_text = AsyncMock()

    ctx = patch.multiple(
        "src.app.handlers.callback_handlers",
        bot=mock_bot,
        get_admin=AsyncMock(
            return_value=MagicMock(is_active=True, language_code="en")
        ),
        confirm_pending_example_as_not_spam=AsyncMock(return_value=row),
        add_member=AsyncMock(side_effect=add_member_side_effect),
        set_moderation_events=AsyncMock(),
    )
    return ctx, mock_bot


@pytest.mark.asyncio
async def test_unban_failure_does_not_sink_the_other_legs():
    """A reset on the unban leg must not abort the handler or skip the edit.

    Bite: on the old TaskGroup code the exception escaped and the handler
    returned `callback_error_marking_not_spam` with no edit attempted.
    """
    callback = _make_callback()
    row = {"chat_id": 456, "message_id": 100, "effective_user_id": 123}
    ctx, mock_bot = _patches(
        row,
        unban_side_effect=ConnectionResetError(104, "Connection reset by peer"),
    )

    with ctx:
        result = await handle_spam_ignore_callback(callback)

    assert result == "callback_marked_as_not_spam"
    # The notification edit still ran — this is the leg the TaskGroup cancelled.
    mock_bot.edit_message_text.assert_awaited_once()


@pytest.mark.asyncio
async def test_notification_states_failure_when_unban_failed():
    """The final line must say ⚠️, never ✅, when the unban leg failed.

    Bite: on the old code the green ✅ answer fired before any work ran, so a
    failed unban still produced a ✅.
    """
    callback = _make_callback()
    row = {"chat_id": 456, "message_id": 100, "effective_user_id": 123}
    ctx, mock_bot = _patches(
        row,
        unban_side_effect=ConnectionResetError(104, "Connection reset by peer"),
    )

    with ctx:
        await handle_spam_ignore_callback(callback)

    text = mock_bot.edit_message_text.await_args.kwargs["text"]
    assert "⚠️" in text
    assert "✅" not in text


@pytest.mark.asyncio
async def test_notification_states_success_when_unban_succeeded():
    """Positive control: a clean run still reports ✅, so the fix cannot
    silence the success path."""
    callback = _make_callback()
    row = {"chat_id": 456, "message_id": 100, "effective_user_id": 123}
    ctx, mock_bot = _patches(row)

    with ctx:
        result = await handle_spam_ignore_callback(callback)

    assert result == "callback_marked_as_not_spam"
    text = mock_bot.edit_message_text.await_args.kwargs["text"]
    assert "✅" in text
    assert "⚠️" not in text


@pytest.mark.asyncio
async def test_db_leg_failure_still_reports_success():
    """A failed DB leg is bookkeeping: the unban still succeeded, so the admin
    must still see ✅ and the handler must not error."""
    callback = _make_callback()
    row = {"chat_id": 456, "message_id": 100, "effective_user_id": 123}
    ctx, mock_bot = _patches(row, add_member_side_effect=RuntimeError("db down"))

    with ctx:
        result = await handle_spam_ignore_callback(callback)

    assert result == "callback_marked_as_not_spam"
    text = mock_bot.edit_message_text.await_args.kwargs["text"]
    assert "✅" in text


@pytest.mark.asyncio
async def test_bare_ack_only_one_answer():
    """Exactly one callback answer, and it carries no outcome claim (#166).

    The old code answered with "✅ Message added as safe example" before the
    unban was attempted; a later failure then produced a second, contradictory
    answer.
    """
    callback = _make_callback()
    row = {"chat_id": 456, "message_id": 100, "effective_user_id": 123}
    ctx, _mock_bot = _patches(
        row,
        unban_side_effect=ConnectionResetError(104, "Connection reset by peer"),
    )

    with ctx:
        await handle_spam_ignore_callback(callback)

    assert callback.answer.await_count == 1
    args, kwargs = callback.answer.await_args
    assert not args, "ack must be bare — no outcome text before the work runs"
    assert kwargs.get("show_alert", False) is False
