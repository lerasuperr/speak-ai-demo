from app.bot.utils.sheets.const import (AUX_HEADERS_ADS as AUX_HEADERS, 
                                        AUX_START_COL_ADS as AUX_START_COL, 
                                        RES_HEADERS_ADS as RES_HEADERS, 
                                        RES_START_COL_ADS as RES_START_COL, 
                                        WORKSHEET_ADS as WORKSHEET)
from  app.bot.utils.sheets.sheets_common import get_agcm, get_sheets_config, is_sheets_enabled, spawn_background

async def _open_ws():
    config = get_sheets_config()
    if not config:
        return None

    agc = await get_agcm().authorize()
    sh = await agc.open_by_key(config["spreadsheet_id"])

    try:
        ws = await sh.worksheet(WORKSHEET)
    except Exception:
        ws = await sh.add_worksheet(title=WORKSHEET, rows=5000, cols=6)

    try:
        await ws.resize(cols=6)
    except Exception:
        pass

    await ws.update("A1", [AUX_HEADERS])
    await ws.update("E1", [RES_HEADERS])
    return ws


async def _next_empty_row(ws, col_index: int) -> int:
    vals = await ws.col_values(col_index)
    return max(len(vals) + 1, 2)

async def ads_append_aux(link: str, tg_id: int) -> None:
    ws = await _open_ws()
    row = await _next_empty_row(ws, AUX_START_COL)
    await ws.update(f"A{row}:B{row}", [[link, str(tg_id)]])

async def ads_upsert_link_count(link: str) -> None:
    ws = await _open_ws()

    col_e = await ws.col_values(RES_START_COL)
    if link in col_e:
        row_idx = col_e.index(link) + 1
        # F = RES_COL + 1
        cell = await ws.cell(row_idx, RES_START_COL + 1)
        try:
            current = int(cell.value or 0)
        except ValueError:
            current = 0
        await ws.update_cell(row_idx, RES_START_COL + 1, str(current + 1))
        return

    row = await _next_empty_row(ws, RES_START_COL)
    await ws.update(f"E{row}:F{row}", [[link, "1"]])


def bg_ads_append_aux(*args, **kwargs):
    if not is_sheets_enabled():
        return None
    
    return spawn_background(ads_append_aux(*args, **kwargs), label="ads-append-aux")

def bg_ads_upsert_link_count(*args, **kwargs):
    if not is_sheets_enabled():
        return None
    return spawn_background(ads_upsert_link_count(*args, **kwargs), label="ads-upsert-count")
