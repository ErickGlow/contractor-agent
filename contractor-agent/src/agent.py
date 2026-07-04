"""Transport-agnostic negotiation agent.

Knows nothing about Telegram, Sheets, or delays — it takes a conversation
history and a task brief, and returns a structured decision. bot.py wires
this to the actual chat platform.
"""

import json
from dataclasses import dataclass, field
from typing import Literal

import anthropic

from .config import Config
from .prompts import OPENING_MESSAGE_PROMPT, SYSTEM_PROMPT

Status = Literal["continue", "need_review", "done"]


@dataclass
class AgentReply:
    message: str
    status: Status
    extracted_fields: dict
    review_reason: str | None = None


@dataclass
class ConversationState:
    """Everything the agent needs to keep going with one contractor thread."""

    task_brief: str
    history: list[dict] = field(default_factory=list)  # [{"role": "user"/"assistant", "content": str}]
    fields: dict = field(default_factory=lambda: {"price": None, "timeline": None, "conditions": None})


class ContractorAgent:
    def __init__(self, config: Config):
        self._client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self._model = config.claude_model

    def _call(self, system_prompt: str, history: list[dict]) -> AgentReply:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=500,
            system=system_prompt,
            messages=history,
        )
        raw_text = "".join(block.text for block in response.content if block.type == "text")
        parsed = json.loads(raw_text)
        return AgentReply(
            message=parsed.get("message", ""),
            status=parsed.get("status", "need_review"),
            extracted_fields=parsed.get("extracted_fields", {}),
            review_reason=parsed.get("review_reason"),
        )

    def open_conversation(self, state: ConversationState) -> AgentReply:
        """Generate the first outbound message for a new contractor thread."""
        system_prompt = SYSTEM_PROMPT.format(task_brief=state.task_brief)
        prompt = OPENING_MESSAGE_PROMPT.format(task_brief=state.task_brief)
        reply = self._call(system_prompt, [{"role": "user", "content": prompt}])
        state.history.append({"role": "assistant", "content": reply.message})
        _merge_fields(state, reply.extracted_fields)
        return reply

    def handle_incoming(self, state: ConversationState, incoming_text: str) -> AgentReply:
        """Process a reply from the contractor and decide what happens next."""
        state.history.append({"role": "user", "content": incoming_text})
        system_prompt = SYSTEM_PROMPT.format(task_brief=state.task_brief)
        reply = self._call(system_prompt, state.history)
        if reply.message:
            state.history.append({"role": "assistant", "content": reply.message})
        _merge_fields(state, reply.extracted_fields)
        return reply


def _merge_fields(state: ConversationState, new_fields: dict) -> None:
    for key, value in (new_fields or {}).items():
        if value:
            state.fields[key] = value
