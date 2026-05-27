"""
Base Agent Module

Provides the foundational BaseAgent class that all specialized agents inherit from.
Handles MiMo API communication, metrics tracking, and configuration management.
"""

import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Optional

from ..config import AppConfig
from ..models.schemas import AgentMetrics
from ..utils.mimo_client import MiMoClient

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Abstract base class for all content generation agents.
    
    Provides common infrastructure for:
    - MiMo API communication via MiMoClient
    - Configuration management via AppConfig
    - Performance metrics tracking via AgentMetrics
    - Structured logging for observability
    
    Subclasses must implement:
    - _build_system_prompt(): Returns the agent's system prompt
    - run(): Executes the agent's primary task
    """
    
    def __init__(self, config: AppConfig) -> None:
        """
        Initialize the base agent with configuration.
        
        Args:
            config: Application configuration containing API keys, model settings, etc.
        """
        self.config = config
        self.client = MiMoClient(config)
        self.metrics = AgentMetrics(
            agent_name=self.__class__.__name__,
            total_runs=0,
            successful_runs=0,
            failed_runs=0,
            total_tokens_used=0,
            average_response_time_ms=0.0,
        )
        self._response_times: list[float] = []
        logger.info(f"Initialized {self.__class__.__name__}")
    
    @abstractmethod
    def _build_system_prompt(self) -> str:
        """
        Build the system prompt for this agent.
        
        Returns:
            The system prompt string that defines the agent's role and behavior.
        """
        ...
    
    @abstractmethod
    async def run(self, input_data: Any) -> Any:
        """
        Execute the agent's primary task.
        
        Args:
            input_data: The input data for the agent to process.
            
        Returns:
            The agent's output, typically a Pydantic schema instance.
        """
        ...
    
    async def _call_mimo(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        response_format: Optional[dict[str, Any]] = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        Make a call to the MiMo API with metrics tracking.
        
        Args:
            user_message: The user's message content.
            system_prompt: Override the default system prompt.
            model: Override the default model.
            temperature: Override the default temperature.
            max_tokens: Override the default max tokens.
            tools: Optional list of tool definitions for function calling.
            response_format: Optional response format specification.
            **kwargs: Additional parameters passed to the API.
            
        Returns:
            The API response as a dictionary.
            
        Raises:
            Exception: If the API call fails after retries.
        """
        self.metrics.total_runs += 1
        start_time = time.monotonic()
        
        effective_system_prompt = system_prompt or self._build_system_prompt()
        effective_model = model or self.config.default_model
        effective_temperature = temperature if temperature is not None else self.config.default_temperature
        effective_max_tokens = max_tokens or self.config.default_max_tokens
        
        try:
            response = await self.client.chat_completion(
                model=effective_model,
                system_prompt=effective_system_prompt,
                user_message=user_message,
                temperature=effective_temperature,
                max_tokens=effective_max_tokens,
                tools=tools,
                response_format=response_format,
                **kwargs,
            )
            
            # Track successful metrics
            elapsed_ms = (time.monotonic() - start_time) * 1000
            self._response_times.append(elapsed_ms)
            self.metrics.successful_runs += 1
            self.metrics.average_response_time_ms = (
                sum(self._response_times) / len(self._response_times)
            )
            
            # Track token usage if available
            usage = response.get("usage", {})
            if usage:
                total_tokens = usage.get("total_tokens", 0)
                self.metrics.total_tokens_used += total_tokens
            
            logger.debug(
                f"MiMo call completed in {elapsed_ms:.0f}ms | "
                f"model={effective_model} | tokens={usage.get('total_tokens', 'N/A')}"
            )
            
            return response
            
        except Exception as e:
            self.metrics.failed_runs += 1
            logger.error(
                f"MiMo call failed for {self.__class__.__name__}: {e}",
                exc_info=True,
            )
            raise
    
    def get_metrics(self) -> AgentMetrics:
        """
        Get the current metrics for this agent.
        
        Returns:
            A copy of the current AgentMetrics.
        """
        return self.metrics.model_copy()
    
    def reset_metrics(self) -> None:
        """Reset all metrics counters to zero."""
        self.metrics = AgentMetrics(
            agent_name=self.__class__.__name__,
            total_runs=0,
            successful_runs=0,
            failed_runs=0,
            total_tokens_used=0,
            average_response_time_ms=0.0,
        )
        self._response_times.clear()
        logger.info(f"Metrics reset for {self.__class__.__name__}")
