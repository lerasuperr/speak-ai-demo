import asyncio
import logging
from typing import Optional, Literal
from app.bot.utils.date import today_str
from app.bot.utils.sheets.sheets_common import ensure_worksheet_and_headers, get_col_index_map, is_sheets_enabled, spawn_background
from app.bot.utils.sheets.const import (HEADERS_REPORT as HEADERS, 
                                    KEY_TO_HEADER_REPORT as KEY_TO_HEADER, 
                                    WORKSHEET_REPORT as WORKSHEET)

COL_IDX = get_col_index_map(HEADERS)

async def _ensure_user_row(ws, user_id: int, username: Optional[str]) -> int:
    col_user = await ws.col_values(COL_IDX[KEY_TO_HEADER["user_id"]])
    uid = str(user_id)
    if uid in col_user:
        row_idx = col_user.index(uid) + 1

        if username is not None:
            await ws.update_cell(row_idx, COL_IDX[KEY_TO_HEADER["username"]], f"@{username}" if username else "")
        return row_idx

    row = [""] * len(HEADERS)
    row[COL_IDX[KEY_TO_HEADER["user_id"]] - 1] = uid
    row[COL_IDX[KEY_TO_HEADER["username"]] - 1] = f"@{username}" if username else ""
    await ws.append_row(row, value_input_option="RAW")

    col_user = await ws.col_values(COL_IDX[KEY_TO_HEADER["user_id"]])
    return col_user.index(uid) + 1


async def upsert_user_basic(user_id: int, username: Optional[str], start_date: Optional[str]):
    ws = await ensure_worksheet_and_headers(WORKSHEET, HEADERS)
    row_idx = await _ensure_user_row(ws, user_id, username)
    if start_date:
        await ws.update_cell(row_idx, COL_IDX[KEY_TO_HEADER["start_date"]], start_date)


async def increment_counter_existing(user_id: int,
                            field: Literal["voice_messages", "text_messages", "bot_messages"], 
                            inc: int = 1) -> None:
    ws = await ensure_worksheet_and_headers(WORKSHEET, HEADERS)
    row_idx = await _find_row_by_user_id(ws, user_id)
    if row_idx is None:
        return
    
    col = COL_IDX[KEY_TO_HEADER[field]]
    cell = await ws.cell(row_idx, col)
    try:
        current = int(cell.value or 0)
    except ValueError:
        current = 0
    await ws.update_cell(row_idx, col, str(current + int(inc)))

async def _find_row_by_user_id(ws, user_id: int) -> int | None:
    col_user = await ws.col_values(COL_IDX[KEY_TO_HEADER["user_id"]])
    uid = str(user_id)
    return col_user.index(uid) + 1 if uid in col_user else None

async def add_token_usage_existing(user_id: int,
                                   prompt_tokens: int,
                                   completion_tokens: int,
                                   total_tokens: int,) -> None:
    ws = await ensure_worksheet_and_headers(WORKSHEET, HEADERS)
    row_idx = await _find_row_by_user_id(ws, user_id)

    for attempt in range(3):
        row_idx = await _find_row_by_user_id(ws, user_id)
        if row_idx is not None:
            break

        await upsert_user_basic(user_id=user_id, start_date=today_str())
        await asyncio.sleep(0.2 * (2 ** attempt))

    if row_idx is None:
        logging.warning("Token usage skipped: row not found for user_id=%s", user_id)
        return

    async def _read_int(col_name: str) -> int:
        val = (await ws.cell(row_idx, COL_IDX[KEY_TO_HEADER[col_name]])).value
        try:
            return int(val or 0)
        except ValueError:
            return 0

    new_prompt     = (await _read_int("prompt_tokens"))     + int(prompt_tokens)
    new_completion = (await _read_int("completion_tokens")) + int(completion_tokens)
    new_total      = (await _read_int("total_tokens"))      + int(total_tokens)

    await ws.update_cell(row_idx, COL_IDX[KEY_TO_HEADER["prompt_tokens"]],     str(new_prompt))
    await ws.update_cell(row_idx, COL_IDX[KEY_TO_HEADER["completion_tokens"]], str(new_completion))
    await ws.update_cell(row_idx, COL_IDX[KEY_TO_HEADER["total_tokens"]],      str(new_total))


def bg_add_token_usage_existing(*args, **kwargs):
    if not is_sheets_enabled():
        return None
    
    return spawn_background(add_token_usage_existing(*args, **kwargs),
                            label="report-add-usage-existing")

def bg_increment_counter_existing(*args, **kwargs):
    if not is_sheets_enabled():
        return None
    
    return spawn_background(increment_counter_existing(*args, **kwargs),
                            label="report-inc-counter-existing")

def bg_upsert_user_basic(*args, **kwargs):
    if not is_sheets_enabled():
        return None
    
    return spawn_background(upsert_user_basic(*args, **kwargs),
                            label="report-upsert-user-basic")

