import os
import json
import asyncio
import logging
from google.oauth2.service_account import Credentials
from gspread_asyncio import AsyncioGspreadClientManager

_agcm = None

def get_sheets_config():
    spreadsheet_id = os.environ.get("SPREADSHEET_ID")
    creds_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    creds_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")

    if not spreadsheet_id:
        return None

    if not (creds_path or creds_json):
        return None

    return {
        "spreadsheet_id": spreadsheet_id,
        "creds_path": creds_path,
        "creds_json": creds_json,
    }

def is_sheets_enabled() -> bool:
    return get_sheets_config() is not None

def _creds_factory():
    config = get_sheets_config()
    if not config:
        raise RuntimeError("Google Sheets not configured")

    scopes = ["https://www.googleapis.com/auth/spreadsheets"]

    if config["creds_path"]:
        return Credentials.from_service_account_file(config["creds_path"], scopes=scopes)

    return Credentials.from_service_account_info(
        json.loads(config["creds_json"]), scopes=scopes
    )

def get_agcm():
    global _agcm
    if _agcm is None:
        _agcm = AsyncioGspreadClientManager(_creds_factory)
    return _agcm

async def ensure_worksheet_and_headers(title: str, headers: list[str]):

    config = get_sheets_config()
    if not config:
        return None

    agc = await get_agcm().authorize()
    sh = await agc.open_by_key(config["spreadsheet_id"])

    try:
        ws = await sh.worksheet(title)
    except Exception:
        ws = await sh.add_worksheet(title=title, rows=5000, cols=len(headers))

    try:
        await ws.resize(cols=len(headers))
    except Exception:
        pass

    await ws.update("A1", [headers])
    return ws

def get_col_index_map(headers: list[str]):
    return {headers[i]: i + 1 for i in range(len(headers))}

def spawn_background(coro, label: str):
    async def _runner():
        try:
            await coro
        except Exception:
            logging.exception("Background task failed: %s", label)
    return asyncio.create_task(_runner())
