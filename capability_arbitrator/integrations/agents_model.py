"""
Purpose: Connects the Agents SDK's normal model loop to metered compatible HTTP.
Why it exists: A real harness may call a model several times around function tools.
How it works: Uses the SDK Chat Completions model and retries only individual calls.
"""

from typing import Any

try:
    from agents import OpenAIChatCompletionsModel
except ImportError as error:
    raise ImportError(
        "Install capability-arbitrator[agents] for the Agents SDK integration"
    ) from error

from capability_arbitrator.adapters.openai import OpenAICompatible
from capability_arbitrator.adapters.retry import run_with_retries_async


class MeteredChatModel(OpenAIChatCompletionsModel):
    """Use explicit endpoint/model settings without changing global SDK defaults."""

    def __init__(self, gateway: OpenAICompatible, model: str) -> None:
        if not model.strip():
            raise ValueError("Choose an explicit model")
        super().__init__(model=model, openai_client=gateway.async_client)
        self.gateway = gateway

    async def get_response(self, *args: Any, **kwargs: Any) -> Any:
        request = super().get_response
        return await run_with_retries_async(
            self.gateway.config, lambda: request(*args, **kwargs)
        )

    async def stream_response(self, *args: Any, **kwargs: Any) -> Any:
        """Streaming needs a separate usage accumulator and is not supported yet."""
        raise NotImplementedError(
            "Use Runner.run(); streaming is not supported by this integration"
        )
        yield  # Keep the SDK's async iterator interface without making an HTTP call.
