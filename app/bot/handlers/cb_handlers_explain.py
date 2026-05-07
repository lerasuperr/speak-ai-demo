from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery
from app.bot.database.repos.explanation_repo import ExplanationRepo
from app.bot.keyboards.keyboards import kb

from app.bot.utils.msg_lock import lock_for_msg

router_cb_explain = Router()

async def _safe_edit_text(message, *, text: str, parse_mode=None, reply_markup=None):
    try:
        if (message.text or "") == text:
            try:
                await message.edit_reply_markup(reply_markup=reply_markup)
                return
            except TelegramBadRequest as e:
                if "message is not modified" in str(e).lower():
                    return
                raise
        await message.edit_text(text, parse_mode=parse_mode, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            return
        raise

def _extract_mid_from_payload(data: str) -> int | None:
    if ":" not in data:
        return None
    try:
        return int(data.split(":", 1)[1])
    except Exception:
        return None

@router_cb_explain.callback_query(F.data.startswith("explanation_show"))
async def explain_show(callback: CallbackQuery, explanation_repo: ExplanationRepo):
    await callback.answer()

    message = callback.message
    chat_id = message.chat.id
    mid = _extract_mid_from_payload(callback.data)

    if mid is None:
        mid = message.message_id - 1

    async with lock_for_msg(chat_id, message.message_id):
        row = await explanation_repo.fetch_by_msg(chat_id, mid)
        if not row:
            await callback.answer("Пояснение недоступно")
            return

        new_text = row.original if not row.second else f"{row.original}\n\n{row.second}"

        await _safe_edit_text(message,
                              text=new_text, parse_mode="html",
                              reply_markup=await kb.explanation_hide(mid))

@router_cb_explain.callback_query(F.data.startswith("explanation_hide"))
async def explain_hide(callback: CallbackQuery, explanation_repo: ExplanationRepo):
    await callback.answer()

    message = callback.message
    chat_id = message.chat.id
    mid = _extract_mid_from_payload(callback.data)

    if mid is None:
        mid = message.message_id - 1

    async with lock_for_msg(chat_id, message.message_id):
        row = await explanation_repo.fetch_by_msg(chat_id, mid)
        if not row:
            await callback.answer("Исходный текст не найден")
            return

        await _safe_edit_text(message,
                              text=row.original, parse_mode="html",
                              reply_markup=await kb.explanation_show(mid))
