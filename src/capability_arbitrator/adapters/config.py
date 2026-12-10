"""
Purpose: Validates endpoint settings and operator-supplied text pricing.
Why it exists: The adapter must work with direct APIs and compatible proxies.
How it works: Keeps secrets out of records and requires explicit endpoint/model choices.
"""

import os
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator

from capability_arbitrator.models import Name, Record


class TextRates(Record):
    """USD per million tokens for one exact reported model; no built-in prices."""

    reference: Name
    input_per_million: float = Field(ge=0)
    output_per_million: float = Field(ge=0)
    cached_input_per_million: float | None = Field(default=None, ge=0)


class EndpointConfig(Record):
    """Settings belong to the host, never to an untrusted task or Scout reply."""

    base_url: Name
    api_key: SecretStr = Field(repr=False, exclude=True)
    timeout_seconds: float = Field(default=30, gt=0, le=300)
    max_retries: int = Field(default=0, ge=0, le=3, strict=True)
    retry_delay_seconds: float = Field(default=0.25, ge=0, le=10)
    max_output_tokens: int = Field(default=1024, ge=1, le=32768, strict=True)
    structured_output: str = Field(
        default="json_schema", pattern="^(json_schema|json_object)$"
    )
    provider_cost_field: Name | None = None
    provider_cost_header: Name | None = None
    rates: dict[str, TextRates] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_endpoint(self) -> "EndpointConfig":
        """A base URL must not embed credentials or secret query parameters."""
        parsed = urlsplit(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("base_url must be an absolute HTTP or HTTPS endpoint")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Keep credentials and query parameters out of base_url")
        if not self.api_key.get_secret_value().strip():
            raise ValueError("An API key is required by the compatible client")
        return self

    @classmethod
    def from_env(cls, **settings: object) -> "EndpointConfig":
        """Read only the explicitly named endpoint and key; never load .env files."""
        if "api_key" in settings:
            raise ValueError(
                "Supply API keys through ARBITRATOR_API_KEY, not a config file"
            )
        base_url = settings.pop("base_url", None) or os.environ.get(
            "ARBITRATOR_BASE_URL"
        )
        key = os.environ.get("ARBITRATOR_API_KEY")
        if not base_url or not key:
            raise ValueError("Set ARBITRATOR_BASE_URL and ARBITRATOR_API_KEY")
        return cls(base_url=base_url, api_key=key, **settings)
