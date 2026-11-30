"""Shared draft boundary used by the waiter API and the recording workflow."""

from typing import Annotated, Literal, Protocol, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Quantity = Annotated[int, Field(ge=1, le=50, strict=True)]
TicketState = Literal["new", "preparing", "ready", "served", "cancelled"]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DraftInput(ContractModel):
    """The origin belongs to the session. A manually corrected clip still has voice origin."""

    session_id: UUID
    source: Literal["typed", "sample", "voice"]
    text: str = Field(min_length=1)
    recording_id: UUID | None = None

    @model_validator(mode="after")
    def validate_audio_origin(self) -> Self:
        if (self.source == "voice") != (self.recording_id is not None):
            raise ValueError(
                "Only voice drafts carry a recording ID, and every voice draft needs one"
            )
        return self


class Principal(Protocol):
    @property
    def id(self) -> UUID: ...

    @property
    def restaurant_id(self) -> UUID: ...

    @property
    def role(self) -> Literal["owner", "manager", "waiter", "kitchen"]: ...


class MenuCandidate(ContractModel):
    id: UUID
    names: dict[str, str]
    aliases: tuple[str, ...]
    category: str
    available: bool


class SessionLine(ContractModel):
    """One current order line and its enclosing ticket at the time of extraction."""

    target_order_item_id: UUID
    menu_item_id: UUID
    name: str
    order_id: UUID
    order_version: int = Field(ge=1)
    status: TicketState
    quantity: Quantity
    instructions: str


class AddItem(ContractModel):
    type: Literal["add_item"]
    menu_item_id: UUID
    quantity: Quantity
    instructions: str


class ReplaceItem(ContractModel):
    type: Literal["replace_item"]
    target_order_item_id: UUID
    menu_item_id: UUID
    quantity: Quantity
    instructions: str


class RemoveItem(ContractModel):
    type: Literal["remove_item"]
    target_order_item_id: UUID


class ChangeQuantity(ContractModel):
    type: Literal["change_quantity"]
    target_order_item_id: UUID
    quantity: Quantity


class SetInstructions(ContractModel):
    type: Literal["set_instructions"]
    target_order_item_id: UUID
    instructions: str


DraftOperation = Annotated[
    AddItem | ReplaceItem | RemoveItem | ChangeQuantity | SetInstructions,
    Field(discriminator="type"),
]


class DraftIssue(ContractModel):
    id: UUID
    code: Literal["ambiguous", "off_menu", "low_confidence", "unavailable", "invalid_quantity"]
    mention: str = Field(min_length=1)
    message: str = Field(min_length=1)
    candidate_menu_item_ids: tuple[UUID, ...]
    target_order_item_ids: tuple[UUID, ...]


class Proposal(ContractModel):
    operations: tuple[DraftOperation, ...]
    issues: tuple[DraftIssue, ...]


class Extractor(Protocol):
    """Candidates and lines are prefiltered by the service for the current restaurant/session."""

    async def extract(
        self,
        text: str,
        *,
        menu: tuple[MenuCandidate, ...],
        lines: tuple[SessionLine, ...],
        recent_confirmed_turns: tuple[str, ...],
    ) -> Proposal: ...


class DraftService(Protocol):
    """Create a pending draft, performing access and menu checks. Return its stored UUID."""

    async def create_from_transcript(self, principal: Principal, draft: DraftInput) -> UUID: ...
