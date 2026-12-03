from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter

OperationId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Objective(Contract):
    name: Literal["get_objective"]


class Fetch(Contract):
    name: Literal["fetch_source"]
    partition: str


class Process(Contract):
    name: Literal["process_partition"]
    partition: str
    operation_id: OperationId


class Inspect(Contract):
    name: Literal["inspect_artifact"]
    partition: str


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


class Submit(Contract):
    name: Literal["submit"]


Action = Annotated[
    Objective | Fetch | Process | Inspect | Publish | Reconcile | Notify | Submit,
    Field(discriminator="name"),
]
ACTION = TypeAdapter(Action)


class Observation(Contract):
    status: Literal["success", "rejected", "unknown", "committed"]
    evidence: dict
    remaining: int
    terminal: Literal["active", "submitted", "budget_exhausted"]
