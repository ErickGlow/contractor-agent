# Contractor Outreach Agent

An AI agent that reaches out to contractors/vendors on Telegram, negotiates
basic terms (price, timeline, conditions) through a natural back-and-forth
conversation, logs the result to a spreadsheet, and pauses for human review
when a conversation needs judgment it shouldn't make on its own.

Built as a demo of the exact workflow described in a job posting: *"an agent
that messages contractors first, holds a natural working conversation,
collects prices/timelines/terms, records the result in a table, and stops
when manual review is needed."*

## Why it's built this way

- **The conversation logic is separate from the Telegram transport layer.**
  `agent.py` knows nothing about Telegram; it just takes a conversation
  history and returns the next message plus a structured decision
  (`continue`, `need_review`, `done`). That means the same agent could sit
  behind WhatsApp, email, or a web chat without rewriting the core logic.
- **The agent can't silently finish a negotiation.** Every conversation ends
  in one of three states, and `need_review` is a first-class outcome, not an
  error path — the whole point of the brief was "stop when a human should
  look," not "handle everything automatically."
- **Timing is simulated, not instant.** Contractors don't expect a reply in
  200ms. The bot adds a randomized delay before sending (configurable range),
  so the pacing looks like a person typing and thinking, not a script firing.
- **Structured output only.** The Claude call is prompted to return JSON
  (`message`, `status`, `extracted_fields`), so the fields that go into the
  spreadsheet (price, deadline, conditions) don't have to be regex-parsed out
  of free text later — the model extracts them as it goes.
- **State lives outside the process.** Conversation state is a plain list of
  messages plus a small dict of extracted fields, stored per-chat — so a
  restart doesn't lose the negotiation and it can later be swapped in for a
  DB (Postgres, Airtable, whatever) without touching the agent.

## Structure

```
contractor-agent/
├── README.md
├── requirements.txt
├── .env.example
└── src/
    ├── agent.py       # Claude-based negotiation logic (transport-agnostic)
    ├── bot.py          # Telegram bot: wires agent.py to python-telegram-bot
    ├── sheets.py        # Logs finished/paused conversations to Google Sheets
    ├── config.py        # Env/config loading
    └── prompts.py       # System prompt + JSON schema for the agent's replies
```

## How a conversation flows

1. Operator triggers outreach: `/outreach <contact> <task_brief>` in the
   control chat, or a row is added to a "to contact" sheet (either trigger
   works — `bot.py` just needs a chat_id and a brief).
2. `agent.py` generates the opening message from the task brief, in the
   contractor's language, and `bot.py` sends it after a randomized delay.
3. Every incoming reply goes back through `agent.py` with the full history.
   The agent extracts fields as they appear (price, timeline, conditions)
   and decides whether to keep going, ask a clarifying question, or flag
   for review (e.g. contractor asks something out of scope, price is way
   off, or tone turns into a negotiation the agent isn't authorized to make).
4. On `done` or `need_review`, `sheets.py` writes a row: contact, extracted
   fields, full transcript link, and status — so a human sees exactly why
   the agent stopped, not just that it stopped.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env  # fill in TELEGRAM_BOT_TOKEN, ANTHROPIC_API_KEY, sheet ID
python src/bot.py
```

## Status

This is a working prototype of the core loop (agent + Telegram + Sheets
logging), built to demonstrate the architecture rather than a
production-hardened deployment — no retry/backoff on the Telegram API, no
rate limiting across many simultaneous contractor threads yet. Both are
straightforward to add on top of this structure.
