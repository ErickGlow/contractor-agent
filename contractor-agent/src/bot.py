"""Telegram transport layer. Wires agent.py to python-telegram-bot.

Run with: python -m src.bot
"""

import asyncio
import logging
import random

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from .agent import ConversationState, ContractorAgent
from .config import load_config
from .sheets import log_conversation

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("contractor-agent")

# chat_id -> ConversationState. In-memory for the demo; swap for redis/db to survive restarts.
active_conversations: dict[int, ConversationState] = {}


async def _human_delay(config) -> None:
    """Wait a randomized amount of time so replies don't look instant."""
    delay = random.uniform(config.min_delay_seconds, config.max_delay_seconds)
    await asyncio.sleep(delay)


async def outreach_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Operator triggers: /outreach <chat_id> <task brief text>"""
    if not context.args or len(context.args) < 2:
        await update.message.reply_text("Usage: /outreach <chat_id> <task brief>")
        return

    target_chat_id = int(context.args[0])
    task_brief = " ".join(context.args[1:])

    config = context.bot_data["config"]
    agent: ContractorAgent = context.bot_data["agent"]

    state = ConversationState(task_brief=task_brief)
    active_conversations[target_chat_id] = state

    reply = agent.open_conversation(state)
    await _human_delay(config)
    await context.bot.send_message(chat_id=target_chat_id, text=reply.message)
    await update.message.reply_text(f"Outreach started for chat {target_chat_id}.")


async def handle_contractor_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    state = active_conversations.get(chat_id)
    if state is None:
        return  # message from a chat we're not tracking — ignore

    config = context.bot_data["config"]
    agent: ContractorAgent = context.bot_data["agent"]

    reply = agent.handle_incoming(state, update.message.text)

    if reply.message:
        await _human_delay(config)
        await context.bot.send_message(chat_id=chat_id, text=reply.message)

    if reply.status in ("done", "need_review"):
        log_conversation(
            config,
            contact=str(chat_id),
            state=state,
            status=reply.status,
            review_reason=reply.review_reason,
        )
        if reply.status == "need_review" and config.control_chat_id:
            await context.bot.send_message(
                chat_id=config.control_chat_id,
                text=(
                    f"Needs review — chat {chat_id}\n"
                    f"Reason: {reply.review_reason}\n"
                    f"Collected so far: {state.fields}"
                ),
            )
        del active_conversations[chat_id]


def main() -> None:
    config = load_config()
    agent = ContractorAgent(config)

    application = Application.builder().token(config.telegram_bot_token).build()
    application.bot_data["config"] = config
    application.bot_data["agent"] = agent

    application.add_handler(CommandHandler("outreach", outreach_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_contractor_message))

    log.info("Contractor agent bot starting...")
    application.run_polling()


if __name__ == "__main__":
    main()
