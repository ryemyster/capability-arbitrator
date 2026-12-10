"""
Purpose: Defines public task, capability, decision, and usage contracts for hosts.
Why it exists: A host needs explicit requirements and evidence for each work unit.
How it works: Validates immutable records and keeps missing measurements unknown.
"""

from typing import Annotated, Literal, Self
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Mode = Literal["shadow", "active"]


class Record(BaseModel):
    """Reject misspelled fields, non-finite numbers, and later edits."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, allow_inf_nan=False, hide_input_in_errors=True
    )


class Task(Record):
    """One bounded work unit; risk labels must come from trusted host policy."""

    task_id: Name
    description: Name
    requirements: frozenset[Name] = Field(min_length=1)
    risk: Literal["low", "high", "unknown"] = "unknown"
    externally_consequential: bool = Field(default=False, strict=True)


class Capability(Record):
    """A host-owned worker or tool; registering it never executes it."""

    capability_id: Name
    kind: Literal["deterministic", "llm"]
    satisfies: frozenset[Name] = Field(min_length=1)
    description: Name
    available: bool = Field(default=True, strict=True)
    requires_approval: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def check_name(self) -> Self:
        """Keep host fallback and approval route names unambiguous."""
        if self.capability_id in {"existing_agent", "human_review"}:
            raise ValueError("Capability ID is reserved for a host control route")
        return self


class Usage(Record):
    """One call, including a failed or retried call, with its evidence source."""

    input_tokens: int | None = Field(default=None, ge=0, strict=True)
    output_tokens: int | None = Field(default=None, ge=0, strict=True)
    cost_usd: float | None = Field(default=None, ge=0)
    token_source: Literal["measured", "unknown", "no_model"] = "unknown"
    cost_source: Literal["provider", "configured", "unknown", "no_model"] = "unknown"
    model: Name | None = None
    requested_model: Name | None = None
    reported_model: Name | None = None
    pricing_reference: Name | None = None
    cached_input_tokens: int | None = Field(default=None, ge=0, strict=True)
    reasoning_output_tokens: int | None = Field(default=None, ge=0, strict=True)
    request_id: Name | None = None
    http_status: int | None = Field(default=None, ge=100, le=599, strict=True)
    latency_ms: float | None = Field(default=None, ge=0)

    @classmethod
    def no_model(cls) -> Self:
        """Use only when this stage is known to make no model calls."""
        return cls(
            input_tokens=0,
            output_tokens=0,
            cost_usd=0,
            token_source="no_model",
            cost_source="no_model",
        )

    @model_validator(mode="after")
    def check_sources(self) -> Self:
        """Prevent an unknown call or incomplete price from looking free."""
        tokens = (self.input_tokens, self.output_tokens)
        if self.token_source == "unknown" and tokens != (None, None):
            raise ValueError("Unknown token usage must have null counts")
        if self.token_source != "unknown" and None in tokens:
            raise ValueError("Measured usage needs both token counts")
        if self.cost_source == "unknown" and self.cost_usd is not None:
            raise ValueError("Unknown cost must be null")
        if self.cost_source in {"provider", "configured"}:
            if self.cost_usd is None or not self.model or not self.pricing_reference:
                raise ValueError("Known model cost needs a model and pricing reference")
        if "no_model" in (self.token_source, self.cost_source):
            if (self.token_source, self.cost_source, tokens, self.cost_usd) != (
                "no_model",
                "no_model",
                (0, 0),
                0,
            ):
                raise ValueError("No-model usage must have zero tokens and zero cost")
        return self


class ScoutResult(Record):
    """A host Scout adapter must report every attempt, even on a poor decision."""

    capability_id: Name
    confidence: float = Field(ge=0, le=1)
    rationale: Name
    calls: tuple[Usage, ...] = Field(default=(Usage(),), min_length=1)
    retries: int = Field(default=0, ge=0, strict=True)

    @model_validator(mode="after")
    def check_calls(self) -> Self:
        """A Scout is a model call, and every retry needs its own usage row."""
        if any(call.token_source == "no_model" for call in self.calls):
            raise ValueError("Scout calls cannot be labeled no_model")
        if len(self.calls) < self.retries + 1:
            raise ValueError("Report usage for every Scout attempt, including retries")
        return self


class ScoutFailure(RuntimeError):
    """Let a host adapter preserve known usage when classification fails."""

    def __init__(
        self,
        calls: tuple[Usage, ...] = (Usage(),),
        retries: int | None = None,
    ) -> None:
        super().__init__("Scout could not choose a route")
        if retries is not None and (type(retries) is not int or retries < 0):
            raise ValueError("Scout retries must be a nonnegative integer or unknown")
        reported = tuple(Usage.model_validate(call) for call in calls)
        missing = (
            max(0, retries + 1 - len(reported))
            if retries is not None
            else int(Usage() not in reported)
        )
        self.calls = reported + (Usage(),) * missing
        self.retries = retries


class Decision(Record):
    """The recommendation and effective route are deliberately separate."""

    decision_id: str = Field(default_factory=lambda: str(uuid4()))
    task_id: Name
    policy_version: str = "task-routing-v1"
    mode: Mode
    route: Literal["existing_agent", "capability", "human_review"]
    capability_id: Name | None = None
    recommended_capability: Name | None = None
    source: Literal["rules", "scout", "fallback", "safety"]
    rationale: Name
    requirements: tuple[str, ...]
    task_risk: Literal["low", "high", "unknown"]
    externally_consequential: bool
    eligible_capabilities: tuple[str, ...] = ()
    confidence: float | None = Field(default=None, ge=0, le=1)
    scout_calls: tuple[Usage, ...] = ()
    scout_capability_id: Name | None = None
    scout_rationale: Name | None = None
    scout_retries: int | None = Field(default=0, ge=0)
    latency_ms: float = Field(ge=0)


class HumanOverride(Record):
    """An operator's approval, denial, or change of route, captured by the host."""

    action: Literal["approve", "deny", "reroute"]
    from_route: Name
    to_route: Name
    reason: Name
    actor: Name


class Outcome(Record):
    """Host-reported execution, quality, and all downstream model calls."""

    run_id: str = Field(default_factory=lambda: str(uuid4()))
    run_source: Name = "host"
    error_type: Name | None = None
    executed_route: Name
    completed: bool | None = Field(default=None, strict=True)
    verification: Literal["passed", "failed", "not_run"] = "not_run"
    quality_score: float | None = Field(default=None, ge=0, le=1)
    latency_ms: float = Field(ge=0)
    retries: int | None = Field(default=None, ge=0, strict=True)
    worker_calls: tuple[Usage, ...] = Field(default=(Usage(),), min_length=1)
    verification_calls: tuple[Usage, ...] = ()
    verification_retries: int | None = Field(default=None, ge=0, strict=True)
    other_cost_usd: float | None = Field(default=None, ge=0)
    other_cost_reference: Name | None = None
    human_overrides: tuple[HumanOverride, ...] = ()

    @model_validator(mode="after")
    def check_verification(self) -> Self:
        """A performed check must say whether it called a model."""
        if self.verification != "not_run" and not self.verification_calls:
            raise ValueError(
                "Report verifier usage; use Usage.no_model() for code checks"
            )
        if (self.other_cost_usd is None) != (self.other_cost_reference is None):
            raise ValueError(
                "Other costs need an amount and a reference explaining scope"
            )
        return self
