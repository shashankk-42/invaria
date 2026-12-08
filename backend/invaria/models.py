from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class Evidence(BaseModel):
    id: str
    file: str
    line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    snippet: str
    kind: str
    artifact_sha256: str | None = None
    device_id: str | None = None
    config_type: str | None = None
    xml_locator: str | None = None
    normalized_text_sha256: str | None = None


class Finding(BaseModel):
    id: str
    rule_id: str
    title: str
    category: Literal["authorization", "business_logic", "injection", "secrets", "configuration"]
    severity: Literal["critical", "high", "medium", "low"]
    confidence: float = Field(ge=0, le=1)
    route: str | None = None
    summary: str
    impact: str
    remediation: str
    assumptions: list[str] = Field(default_factory=list)
    attack_path: list[str] = Field(default_factory=list)
    evidence: list[Evidence]
    references: list[dict] = Field(default_factory=list)
    # The deterministic INVARIANT ledger records why a candidate passed its
    # evidence gate. It is intentionally separate from optional model prose.
    algorithm: dict | None = None
    verification: str = "static-evidence-verified"
    reasoning: dict | None = None
    review_status: Literal["open", "confirmed", "dismissed"] = "open"
    review_note: str = ""
    review_revision: int = 0
    trace: dict | None = None
    comparison: dict | None = None


class Reasoning(BaseModel):
    verdict: Literal["consistent", "uncertain", "not_supported"]
    explanation: str = Field(max_length=4000)
    assumptions: list[str] = Field(max_length=12)
    remediation: str = Field(max_length=4000)
    evidence_ids: list[str] = Field(min_length=1, max_length=30)


class ScanRequest(BaseModel):
    source: Literal["github", "fixture"] = "github"
    repository: str = Field(min_length=1, max_length=300)
    use_model: bool = False


class ReviewAssignment(BaseModel):
    assignee: str = Field(default="", max_length=120)
    due_date: date | None = None
    follow_up: Literal["pending", "in_progress", "done"] = "pending"

    @field_validator("assignee")
    @classmethod
    def clean_assignee(cls, value):
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Use a single-line assignee name.")
        return value.strip()


class Feedback(BaseModel):
    expected_review_revision: int | None = Field(default=None, ge=0)
    status: Literal["open", "confirmed", "dismissed"] | None = None
    note: str = Field(default="", max_length=2000)
    assignment: ReviewAssignment | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if self.status is None and self.assignment is None:
            raise ValueError("Provide a review status or assignment.")
        if self.assignment is not None and self.expected_review_revision is None:
            raise ValueError("Provide the current review revision to update an assignment.")
        return self


class InvestigationRequest(BaseModel):
    scan_id: str = Field(min_length=1, max_length=36)
    question: str = Field(min_length=1, max_length=1000)
    baseline_scan_id: str | None = Field(default=None, min_length=1, max_length=36)
    intent: Literal["authorization", "sensitive_writes", "path", "changes"] | None = None
    entity_id: str | None = Field(default=None, max_length=80)
    use_model: bool = False


class ComparisonRequest(BaseModel):
    baseline_scan_id: str = Field(min_length=1, max_length=36)
    candidate_scan_id: str = Field(min_length=1, max_length=36)
