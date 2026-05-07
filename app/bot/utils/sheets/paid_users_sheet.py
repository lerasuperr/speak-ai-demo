from typing import Optional
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from app.bot.utils.sheets.sheets_common import ensure_worksheet_and_headers, get_col_index_map, is_sheets_enabled, spawn_background
from app.bot.utils.sheets.const import (HEADERS_PAID as HEADERS, 
                                    KEY_TO_HEADER_PAID as KEY_TO_HEADER, 
                                    WORKSHEET_PAID as WORKSHEET)

COL_IDX = get_col_index_map(HEADERS)

def _to_money(x, precision: int = 2) -> str:
    try:
        d = Decimal(str(x))
    except (InvalidOperation, ValueError) as e:
        raise ValueError(f"Invalid amount: {x}") from e
    quant = Decimal(10) ** -precision

    return str(d.quantize(quant, rounding=ROUND_HALF_UP))

async def append_payment_row(user_id: int,
                             username: Optional[str],
                             start_date: str,
                             subscription_date: str,
                             purchase_amount,
                             payment_method: str,) -> None:
    ws = await ensure_worksheet_and_headers(WORKSHEET, HEADERS)

    row = [""] * len(HEADERS)
    row[COL_IDX[KEY_TO_HEADER["user_id"]] - 1] = str(user_id)
    row[COL_IDX[KEY_TO_HEADER["username"]] - 1] = f"@{username}" if username else ""
    row[COL_IDX[KEY_TO_HEADER["start_date"]] - 1] = start_date
    row[COL_IDX[KEY_TO_HEADER["subscription_date"]] - 1] = subscription_date
    row[COL_IDX[KEY_TO_HEADER["purchase_amount"]] - 1] = _to_money(purchase_amount, precision=2)
    row[COL_IDX[KEY_TO_HEADER["payment_method"]] - 1] = str(payment_method or "").strip()

    await ws.append_row(row, value_input_option="RAW")

def bg_append_payment_row(*args, **kwargs):
    if not is_sheets_enabled():
        return None
    
    return spawn_background(append_payment_row(*args, **kwargs),
                            label="paid-append-row")
