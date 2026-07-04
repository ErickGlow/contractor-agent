import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    anthropic_api_key: str
    claude_model: str
    google_sheet_id: str
    google_service_account_json: str
    control_chat_id: str  # chat where the operator triggers outreach / gets pinged for review
    min_delay_seconds: float
    max_delay_seconds: float


def load_config() -> Config:
    return Config(
        telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
        anthropic_api_key=os.environ["ANTHROPIC_API_KEY"],
        claude_model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-5"),
        google_sheet_id=os.environ.get("GOOGLE_SHEET_ID", ""),
        google_service_account_json=os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", ""),
        control_chat_id=os.environ.get("CONTROL_CHAT_ID", ""),
        min_delay_seconds=float(os.environ.get("MIN_DELAY_SECONDS", "8")),
        max_delay_seconds=float(os.environ.get("MAX_DELAY_SECONDS", "45")),
    )
