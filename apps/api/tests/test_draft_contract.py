"""Ensure extraction proposals and transcript origins can cross the shared draft boundary."""

import json
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.service.draft_contract import DraftInput, Proposal

FIXTURES = Path(__file__).resolve().parents[3] / "contracts" / "fixtures"


@pytest.mark.parametrize("name", ["first-draft", "ambiguous-draft", "audio-draft"])
def test_draft_examples_match_provider_proposal_and_service_input(name):
    draft = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    proposal = Proposal.model_validate({key: draft[key] for key in ("operations", "issues")})
    assert proposal.model_dump(mode="json") == {key: draft[key] for key in ("operations", "issues")}
    DraftInput.model_validate(
        {key: draft[key] for key in ("session_id", "source", "text", "recording_id")}
    )


@pytest.mark.parametrize(
    ("source", "recording"),
    [("voice", None), ("sample", UUID(int=1)), ("typed", UUID(int=1))],
)
def test_recording_reference_matches_origin(source, recording):
    with pytest.raises(ValidationError):
        DraftInput(session_id=UUID(int=2), source=source, text="One coffee", recording_id=recording)


def test_extraction_rejects_invalid_additions():
    with pytest.raises(ValidationError):
        Proposal(
            operations=[
                {"type": "add_item", "menu_item_id": UUID(int=1), "quantity": 0, "instructions": ""}
            ],
            issues=[],
        )
