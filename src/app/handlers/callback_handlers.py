import asyncio
import contextlib
import html
import logging
from collections.abc import Awaitable
from datetime import UTC, datetime
from typing import Any

from aiogram import F, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from ..common.bot import bot
from ..common.telegram_errors import (
    is_message_not_found_error,
    is_message_not_modified_error,
)
from ..common.utils import (
    get_add_to_group_url,
    load_config,
    user_display_label,
)
from ..database import (
    get_admin,
    get_admin_groups,
    get_group,
    update_admin_language,
)
from ..database.group_operations import add_member, set_moderation_events
from ..database.spam_examples import (
    confirm_pending_example_as_not_spam,
    confirm_pending_example_as_spam,
)
from ..i18n import HELP_PAGE_CALLBACK_KEYS, resolve_lang, t
from .command_handlers import _format_topic_age
from .dp import dp
from .handle_spam import ban_user_for_spam

logger = logging.getLogger(__name__)


async def _answer_safe(
    callback: CallbackQuery, text: str | None = None, *, show_alert: bool = False
) -> None:
    """Answer a callback, swallowing errors (already answered / query too old).

    The Delete-spam handler acks the callback immediately (before any network
    work) so the Telegram client stops retrying the press — a slow answer causes
    duplicate updates with fresh update_ids (see #33). Any later outcome popup is
    then a no-op, so all answers go through this safe wrapper.
    """
    with contextlib.suppress(Exception):
        if text is None:
            await callback.answer()
        else:
            await callback.answer(text, show_alert=show_alert)


@dp.callback_query(F.data.startswith("lang_set:"))
async def handle_lang_set_callback(callback: CallbackQuery) -> str:
    """Handle language selection. Callback data: lang_set:ru or lang_set:en."""
    if not callback.data or not callback.message or not callback.from_user:
        return "callback_invalid_data"
    parts = callback.data.split(":")
    if len(parts) != 2 or parts[1] not in ("ru", "en"):
        return "callback_invalid_lang"
    lang = parts[1]
    admin_id = callback.from_user.id
    await update_admin_language(admin_id, lang)
    confirm_text = (
        t(lang, "lang.changed_ru") if lang == "ru" else t(lang, "lang.changed_en")
    )
    await _answer_safe(callback, confirm_text)
    if callback.message and isinstance(callback.message, types.Message):
        try:
            await callback.message.edit_text(confirm_text, parse_mode="HTML")
        except TelegramBadRequest as exc:
            # Re-tap of the same language: the edit is a no-op. Expected.
            if not is_message_not_modified_error(exc):
                raise
    return "callback_lang_set"


@dp.callback_query(F.data.in_(HELP_PAGE_CALLBACK_KEYS))
async def handle_help_pages(callback: CallbackQuery) -> str:
    """Show a help subsection; callback_data is the same string as the t() key."""
    if not callback.message or not isinstance(callback.message, types.Message):
        await _answer_safe(
            callback, t("en", "callback.message_inaccessible"), show_alert=True
        )
        return "callback_message_inaccessible"

    admin_id = callback.from_user.id if callback.from_user else 0
    admin = await get_admin(admin_id)
    lang = resolve_lang(callback.from_user, admin)

    callback_data = callback.data or ""
    if callback_data == "help.getting_started":
        text = t(lang, callback_data, add_to_group_url=get_add_to_group_url())
    else:
        text = t(lang, callback_data)
    if text == callback_data:
        text = t(lang, "help.default_page")

    back_button = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t(lang, "help.back_button"),
                    callback_data="help_back",
                )
            ]
        ]
    )

    # Ack first: the answer is what clears the client's spinner, so it must not
    # be conditional on the edit below. Editing first left every failed edit
    # unanswered — the member saw a failure popup and tapped again, each tap
    # logging two dispatcher ERRORs (#52).
    await _answer_safe(callback)

    try:
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=back_button,
            disable_web_page_preview=True,
        )
    except TelegramBadRequest as exc:
        # A repeat tap on the same page is refused as a no-op edit. Expected:
        # the member is already looking at this page. Anything else is real.
        if not is_message_not_modified_error(exc):
            raise

    return f"{callback_data}_shown"


@dp.callback_query(F.data == "help_back")
async def handle_help_back(callback: CallbackQuery) -> str:
    """Return to the main help menu."""
    if not callback.message or not isinstance(callback.message, types.Message):
        await _answer_safe(
            callback, t("en", "callback.message_inaccessible"), show_alert=True
        )
        return "callback_message_inaccessible"

    admin_id = callback.from_user.id if callback.from_user else 0
    admin = await get_admin(admin_id)
    lang = resolve_lang(callback.from_user, admin)

    text = t(lang, "help.main")
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t(lang, "help.buttons.getting_started"),
                    callback_data="help.getting_started",
                ),
                InlineKeyboardButton(
                    text=t(lang, "help.buttons.training"),
                    callback_data="help.training",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=t(lang, "help.buttons.moderation"),
                    callback_data="help.moderation",
                ),
                InlineKeyboardButton(
                    text=t(lang, "help.buttons.commands"),
                    callback_data="help.commands",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=t(lang, "help.buttons.payment"),
                    callback_data="help.payment",
                ),
                InlineKeyboardButton(
                    text=t(lang, "help.buttons.support"),
                    callback_data="help.support",
                ),
            ],
        ]
    )

    # Ack first — see handle_help_pages: the answer clears the spinner and must
    # not depend on the edit succeeding (#52).
    await _answer_safe(callback)

    try:
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=keyboard,
            disable_web_page_preview=True,
        )
    except TelegramBadRequest as exc:
        if not is_message_not_modified_error(exc):
            raise
    return "help_back_shown"


@dp.callback_query(F.data.startswith("mark_as_not_spam:"))
async def handle_spam_ignore_callback(callback: CallbackQuery) -> str:
    """
    Обработчик колбэка для подтверждения сообщения как не спам.
    Callback data: mark_as_not_spam:{pending_id}
    """
    try:
        admin_id = callback.from_user.id

        if not callback.data or not callback.message:
            return "callback_invalid_data"

        admin = await get_admin(admin_id)
        lang = resolve_lang(callback.from_user, admin)
        # Ack bare, BEFORE any network work (#166). This used to answer with a
        # green "✅ Message added as safe example" here — before the unban had
        # even been attempted. When the unban then failed, the admin had already
        # been told it worked and got a red error popup on top: two answers for
        # one press, the first one a lie. Outcome feedback is now conveyed once,
        # via the notification-message edit, once the work is actually done.
        await _answer_safe(callback)
        parts = callback.data.split(":")
        if len(parts) < 2:
            return "callback_invalid_data_format"

        try:
            pending_id = int(parts[1])
        except ValueError:
            return "callback_invalid_data_format"

        row = await confirm_pending_example_as_not_spam(pending_id, admin_id)

        message = callback.message
        if not isinstance(message, types.Message):
            return "callback_invalid_message_type"

        # Preserve HTML formatting (message.text is plain text; entities hold formatting)
        message_text = (
            getattr(message, "html_text", None) or message.text or message.caption or ""
        )
        # The notification line is composed AFTER the legs run, so it can report
        # what actually happened rather than what was hoped for (#166).
        if row and "chat_id" in row:
            group_id = row["chat_id"]
            effective_user_id = row["effective_user_id"]

            # Each leg runs independently (#166). This was an asyncio.TaskGroup,
            # which is all-or-nothing: one transient ConnectionResetError on the
            # unban leg cancelled the notification edit and raised an
            # ExceptionGroup, so the admin got a green ✅ toast followed by a red
            # error for an operation that had actually succeeded — Telegram had
            # processed the unban before the connection died, and both DB legs
            # had already completed.
            #
            # A failed leg must never sink the others, and a partial success must
            # not be reported to the admin as a total failure. Failures are
            # logged per-leg so they stay greppable without lying in the UI.
            probation_min = int(
                load_config().get("spam", {}).get("probation_min_events", 3)
            )
            outcomes: dict[str, BaseException | None] = {}

            async def _leg(name: str, coro: Awaitable[Any]) -> None:
                try:
                    await coro
                    outcomes[name] = None
                except Exception as e:  # noqa: BLE001 — one leg must not sink the rest
                    outcomes[name] = e
                    logger.warning(
                        "mark_as_not_spam: %s leg failed for chat=%s user=%s: %s",
                        name,
                        group_id,
                        effective_user_id,
                        e,
                        extra={"pending_id": pending_id},
                    )

            await asyncio.gather(
                _leg(
                    "unban",
                    bot.unban_chat_sender_chat(
                        group_id, sender_chat_id=effective_user_id
                    )
                    if effective_user_id < 0
                    else bot.unban_chat_member(
                        group_id, effective_user_id, only_if_banned=True
                    ),
                ),
                _leg("add_member", add_member(group_id, effective_user_id)),
                _leg(
                    "moderation_events",
                    set_moderation_events(group_id, effective_user_id, probation_min),
                ),
            )

            failed = sorted(k for k, v in outcomes.items() if v is not None)
            if failed:
                logger.warning(
                    "mark_as_not_spam: pending %s completed with failed leg(s): %s",
                    pending_id,
                    ", ".join(failed),
                    extra={"pending_id": pending_id, "failed_legs": failed},
                )

            # The edit runs LAST, outside the gather, so it can state the real
            # outcome. The unban is the only leg whose failure the admin must be
            # told about: the DB legs are bookkeeping and their failure is logged.
            unban_failed = outcomes.get("unban") is not None
            outcome_line = (
                f"⚠️ <b>{t(lang, 'callback.error_generic')}</b>"
                if unban_failed
                else f"✅ <b>{t(lang, 'callback.safe_added')}</b>"
            )
            with contextlib.suppress(Exception):
                await bot.edit_message_text(
                    chat_id=callback.message.chat.id,
                    message_id=callback.message.message_id,
                    text=f"{message_text}\n\n{outcome_line}",
                    parse_mode="HTML",
                    reply_markup=None,
                )
        else:
            if row is None:
                logger.warning(
                    "mark_as_not_spam: pending record %s not found, skipping unban/add",
                    pending_id,
                    extra={"pending_id": pending_id},
                )
            elif row.get("already_confirmed"):
                prior_admin_id = row.get("admin_id")
                prior_admin = (
                    await get_admin(prior_admin_id) if prior_admin_id else None
                )
                logger.info(
                    "mark_as_not_spam: pending %s already confirmed (by %s) — duplicate callback, skipping",
                    pending_id,
                    user_display_label(
                        username=prior_admin.username if prior_admin else None,
                        user_id=prior_admin_id,
                    ),
                    extra={
                        "pending_id": pending_id,
                        "admin_id": prior_admin_id,
                    },
                )
            with contextlib.suppress(Exception):
                await bot.edit_message_text(
                    chat_id=callback.message.chat.id,
                    message_id=callback.message.message_id,
                    text=(
                        f"{message_text}\n\n"
                        f"✅ <b>{t(lang, 'callback.safe_added')}</b>"
                    ),
                    parse_mode="HTML",
                    reply_markup=None,
                )
        return "callback_marked_as_not_spam"

    except Exception:
        logger.exception("Error in spam ignore callback")
        with contextlib.suppress(Exception):
            admin = (
                await get_admin(callback.from_user.id) if callback.from_user else None
            )
            lang = resolve_lang(callback.from_user, admin)
            await callback.answer(t(lang, "callback.error_generic"), show_alert=True)
        return "callback_error_marking_not_spam"


@dp.callback_query(F.data.startswith("delete_spam_message:"))
async def handle_spam_confirm_callback(callback: CallbackQuery) -> str:
    """
    Handle "Delete" button in notify mode: delete original message, ban spammer,
    remove notification keyboard. Marks pending spam example as confirmed.
    """
    if not callback.data or not callback.from_user:
        return "callback_invalid_data"

    admin = await get_admin(callback.from_user.id)
    lang = resolve_lang(callback.from_user, admin)

    try:
        _, effective_user_id_str, chat_id_str, message_id_str = callback.data.split(":")
        effective_user_id = int(effective_user_id_str)
        chat_id = int(chat_id_str)
        message_id = int(message_id_str)

        if not callback.message:
            logger.warning("No notification message in callback")
            await _answer_safe(
                callback, t(lang, "callback.invalid_callback"), show_alert=True
            )
            return "callback_invalid_message"

        # Ack immediately, before any network work, so the Telegram client stops
        # retrying the press (duplicate updates — see #33). Outcome feedback is
        # conveyed via the notification-message edit below.
        await _answer_safe(callback)

        from .handle_spam import telegram_action

        delete_outcome = "failed"  # deleted | already_gone | no_permission | failed

        async def _notify_perm_error_cb(_e):
            nonlocal delete_outcome
            delete_outcome = "no_permission"
            await _answer_safe(
                callback, t(lang, "callback.delete_no_permission"), show_alert=True
            )

        async def _mark_already_gone_cb(_e):
            nonlocal delete_outcome
            delete_outcome = "already_gone"

        @telegram_action(
            "delete spam message",
            extra_checks=(is_message_not_found_error,),
            on_permission_error=_notify_perm_error_cb,
            on_already_resolved=_mark_already_gone_cb,
        )
        async def _delete_cb():
            nonlocal delete_outcome
            await bot.delete_message(chat_id, message_id)
            delete_outcome = "deleted"

        await _delete_cb()

        if delete_outcome == "deleted":
            await _answer_safe(callback, f"✅ {t(lang, 'callback.spam_deleted')}")

        await confirm_pending_example_as_spam(
            chat_id, message_id, callback.from_user.id
        )

        group = await get_group(chat_id)
        admin_ids = group.admin_ids if group else None
        await ban_user_for_spam(chat_id, effective_user_id, admin_ids, group_title=None)

        # Remove keyboard and append confirmation line (Callback Button UX Pattern)
        msg = callback.message
        if isinstance(msg, types.Message):
            # Preserve HTML formatting (message.text is plain text; entities hold formatting)
            existing_text = (
                getattr(msg, "html_text", None) or msg.text or msg.caption or ""
            )
            if delete_outcome == "deleted":
                updated_text = (
                    f"{existing_text}\n\n✅ <b>{t(lang, 'callback.spam_deleted')}</b>"
                )
            elif delete_outcome == "already_gone":
                # The message was already removed (by hand or by another admin)
                # before this tap. Nothing is wrong: the spam is gone and the
                # bot never needed the right. Telling the owner to grant
                # 'Delete Messages' here was a false instruction (#183).
                updated_text = (
                    f"{existing_text}\n\n✅ <b>{t(lang, 'callback.already_deleted')}</b>"
                )
            elif delete_outcome == "no_permission":
                updated_text = f"{existing_text}\n\n⚠️ <b>{t(lang, 'callback.delete_no_permission')}</b>"
            else:
                # Unexpected failure (network, flood wait, unknown refusal).
                # Do NOT blame a permission that was never the problem (#183).
                updated_text = f"{existing_text}\n\n❌ <b>{t(lang, 'callback.delete_failed')}</b>"
            try:
                await bot.edit_message_text(
                    chat_id=msg.chat.id,
                    message_id=msg.message_id,
                    text=updated_text,
                    parse_mode="HTML",
                    reply_markup=None,
                )
            except TelegramBadRequest as e:
                if not is_message_not_found_error(e):
                    actor = callback.from_user
                    logger.warning(
                        "Failed to edit notification message %s:%s (%s): %s",
                        msg.chat.id,
                        msg.message_id,
                        user_display_label(
                            full_name=actor.full_name if actor else None,
                            username=actor.username if actor else None,
                            user_id=actor.id if actor else None,
                        ),
                        e,
                    )

        return "callback_spam_message_deleted"

    except Exception:
        logger.exception("Error in spam confirm callback")
        with contextlib.suppress(Exception):
            await callback.answer(t(lang, "callback.error_generic"), show_alert=True)
        return "callback_error_deleting_spam"


@dp.callback_query(F.data.startswith("scan_chat:"))
async def handle_scan_chat_callback(callback: CallbackQuery) -> str:
    """Handle chat-topic scan selection. Callback data: scan_chat:<group_id>."""
    if not callback.data or not callback.message or not callback.from_user:
        return "callback_invalid_data"

    parts = callback.data.split(":")
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        return "callback_invalid_scan"

    group_id = int(parts[1])
    admin_id = callback.from_user.id
    admin = await get_admin(admin_id)
    lang = resolve_lang(None, admin)

    # Re-validate the caller is still an admin of this group.
    admin_groups = await get_admin_groups(admin_id)
    group = next((g for g in admin_groups if int(g["id"]) == group_id), None)
    if group is None:
        await _answer_safe(callback, t(lang, "scan.not_admin"), show_alert=True)
        return "callback_scan_not_admin"

    await _answer_safe(callback, t(lang, "scan.ack"))
    title = html.escape(group.get("title") or "", quote=True)

    try:
        if isinstance(callback.message, types.Message):
            await callback.message.edit_text(
                t(lang, "scan.starting", title=title),
                parse_mode="HTML",
                reply_markup=None,
            )
    except TelegramBadRequest:
        pass  # message already edited / not editable — proceeding regardless

    from ..spam.chat_topics import scan_chat_topics

    try:
        result = await scan_chat_topics(group_id)
    except Exception as e:
        logger.warning(
            f"scan_chat_topics raised for group {group_id}: {e}", exc_info=True
        )
        await _reply_scan_result(callback, lang, "scan.error", title=title)
        return "callback_scan_error"

    if result.status == "ok":
        # The scan just wrote topic_updated_at = NOW(), so the age is always
        # "today" — the pre-scan group dict would show a stale value instead.
        age = _format_topic_age(datetime.now(UTC), lang)
        age_note = f" ({age})" if age else ""
        await _reply_scan_result(
            callback,
            lang,
            "scan.success",
            title=title,
            short=html.escape(result.detail, quote=True),
            age=age_note,
        )
    elif result.status in ("title_fallback", "empty_first_scan"):
        await _reply_scan_result(
            callback,
            lang,
            "scan.title_fallback",
            title=title,
            short=html.escape(result.detail, quote=True),
        )
    elif result.status in ("kept_existing", "empty_kept_existing"):
        await _reply_scan_result(callback, lang, "scan.kept_existing", title=title)
    else:
        await _reply_scan_result(
            callback, lang, "scan.failed", title=title, reason=result.detail
        )
    return "callback_scan_done"


async def _reply_scan_result(
    callback: CallbackQuery, lang: str, key: str, **kwargs
) -> None:
    """Edit the picker message with the scan outcome."""
    text = t(lang, key, **kwargs)
    if isinstance(callback.message, types.Message):
        try:
            await callback.message.edit_text(text, parse_mode="HTML")
        except TelegramBadRequest as e:
            if not is_message_not_found_error(e):
                logger.warning(
                    "Failed to edit scan result message: %s",
                    e,
                )
