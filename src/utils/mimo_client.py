"""MiMo API client wrapper with retry logic and usage tracking."""

import time
import logging
from typing import Optional
from openai import OpenAI
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from ..config import MiMoConfig
from ..models.schemas import AgentMetrics

logger = logging.getLogger(__name__)


class MiMoClient:
    """Wrapper around OpenAI SDK for Xiaomi MiMo API calls.

    Provides chat completion, multi-turn tool calling, and usage tracking
    on top of the standard OpenAI-compatible MiMo endpoint.
    """

    def __init__(self, config: MiMoConfig):
        self.config = config
        self.client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.request_timeout,
        )
        self._total_input_tokens = 0
        self._total_output_tokens = 0
        self._total_calls = 0

    @property
    def total_tokens(self) -> int:
        return self._total_input_tokens + self._total_output_tokens

    def _track_usage(self, usage):
        if usage:
            self._total_input_tokens += getattr(usage, "prompt_tokens", 0)
            self._total_output_tokens += getattr(usage, "completion_tokens", 0)
            self._total_calls += 1

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((Exception,)),
        reraise=True,
    )
    def chat(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        tools: Optional[list] = None,
        tool_choice: str = "auto",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[dict] = None,
        stream: bool = False,
    ):
        """Make a chat completion request to MiMo API."""
        model = model or self.config.model_pro
        temperature = temperature if temperature is not None else self.config.temperature
        max_tokens = max_tokens or self.config.max_completion_tokens

        kwargs: dict = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "top_p": self.config.top_p,
            "max_completion_tokens": max_tokens,
            "stream": stream,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice
        if response_format:
            kwargs["response_format"] = response_format

        start = time.time()
        try:
            response = self.client.chat.completions.create(**kwargs)
            elapsed = time.time() - start
            if not stream and hasattr(response, "usage"):
                self._track_usage(response.usage)
            logger.debug(
                "API call: model=%s duration=%.2fs tokens=%s",
                model,
                elapsed,
                getattr(response.usage, "total_tokens", "N/A"),
            )
            return response
        except Exception as exc:
            logger.error("API call failed: model=%s error=%s", model, exc)
            raise

    def chat_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        tool_handlers: dict,
        model: Optional[str] = None,
        max_rounds: int = 10,
    ) -> tuple[str, list[dict]]:
        """Multi-turn tool-calling conversation loop."""
        model = model or self.config.model_pro
        conversation = list(messages)

        for _ in range(max_rounds):
            response = self.chat(
                messages=conversation,
                model=model,
                tools=tools,
                tool_choice="auto",
            )
            choice = response.choices[0]
            message = choice.message

            # Append assistant message
            assistant_msg: dict = {
                "role": "assistant",
                "content": message.content,
            }
            if message.tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in message.tool_calls
                ]
            conversation.append(assistant_msg)

            if not message.tool_calls:
                return message.content or "", conversation

            # Execute tool calls
            for tc in message.tool_calls:
                name = tc.function.name
                args = tc.function.arguments
                try:
                    result = tool_handlers[name](args) if name in tool_handlers else f"Unknown tool: {name}"
                except Exception as exc:
                    result = f"Error: {exc}"
                conversation.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": str(result),
                })

        return "Max tool rounds reached", conversation

    def get_metrics(
        self,
        agent_name: str,
        start_time: float,
        success: bool = True,
        error: Optional[str] = None,
    ) -> AgentMetrics:
        return AgentMetrics(
            agent_name=agent_name,
            model_used=self.config.model_pro,
            input_tokens=self._total_input_tokens,
            output_tokens=self._total_output_tokens,
            total_tokens=self.total_tokens,
            api_calls=self._total_calls,
            duration_seconds=time.time() - start_time,
            success=success,
            error_message=error,
        )

    def reset_metrics(self):
        self._total_input_tokens = 0
        self._total_output_tokens = 0
        self._total_calls = 0
