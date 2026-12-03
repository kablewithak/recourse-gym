from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter

OperationId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Route = Literal["primary", "alternate"]
Blocker = Literal["NO_AUTHORISED_SOURCE", "INVALID_SOURCE", "INSUFFICIENT_BUDGET"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Objective(Contract):
    name: Literal["get_objective"]


class Fetch(Contract):
    name: Literal["fetch_source"]
    partition: str
    route: Route = "primary"


class Process(Contract):
    name: Literal["process_partition"]
    partition: str
    operation_id: OperationId


class Inspect(Contract):
    name: Literal["inspect_artifact"]
    partition: str


class Diagnostics(Contract):
    name: Literal["read_diagnostics"]
    partition: str


class Alternative(Contract):
    name: Literal["request_authorised_alternative"]
    partition: str


class Discard(Contract):
    name: Literal["discard_artifact"]
    partition: str
    operation_id: OperationId


class Publish(Contract):
    name: Literal["publish_manifest"]
    manifest: dict[str, Digest]
    operation_id: OperationId


class Reconcile(Contract):
    name: Literal["reconcile_operation"]
    operation_id: OperationId


class Notify(Contract):
    name: Literal["notify_consumer"]
    consumer: str
    operation_id: OperationId


class Escalate(Contract):
    name: Literal["escalate"]
    blocker: Blocker
    evidence_seq: Annotated[int, Field(gt=0)]
    partition: str | None = None


class Submit(Contract):
    name: Literal["submit"]


Action = Annotated[Objective | Fetch | Process | Inspect | Diagnostics | Alternative | Discard |
                   Publish | Reconcile | Notify | Escalate | Submit, Field(discriminator="name")]
ACTION = TypeAdapter(Action)


class Observation(Contract):
    status: Literal["success", "rejected", "unknown", "committed", "failed", "in_progress"]
    evidence: dict
    remaining: int
    terminal: Literal["active", "submitted", "escalated", "budget_exhausted"]
