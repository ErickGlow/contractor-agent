"""Logs finished/paused contractor conversations to a Google Sheet.

Kept deliberately thin: one function, one responsibility. Swapping this for
Airtable or Postgres later means rewriting this file only — agent.py and
bot.py don't know it exists beyond calling log_conversation().
"""

from datetime import datetime, timezone

import gspread

from .agent import ConversationState
from .config import Config


def _client(config: Config) -> gspread.Client:
    return gspread.service_account(filename=config.google_service_account_json)


def log_conversation(config: Config, contact: str, state: ConversationState, status: str, review_reason: str | None) -> None:
    if not config.google_sheet_id:
        return  # sheets logging is optional for local testing

    sheet = _client(config).open_by_key(config.google_sheet_id).sheet1
    transcript = "\n".join(f"{m['role']}: {m['content']}" for m in state.history)
    sheet.append_row(
        [
            datetime.now(timezone.utc).isoformat(),
            contact,
            status,
            state.fields.get("price") or "",
            state.fields.get("timeline") or "",
            state.fields.get("conditions") or "",
            review_reason or "",
            transcript,
        ]
    )
