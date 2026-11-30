"""First-order extraction is keyless and uses only the supplied restaurant's menu."""

import asyncio
import csv
from pathlib import Path
from uuid import UUID

import pytest

from app.service.draft_contract import MenuCandidate
from app.voice.rules import RulesExtractor

API = Path(__file__).resolve().parents[1]
with (API.parents[1] / "eval/first-orders.tsv").open(encoding="utf-8", newline="") as corpus:
    CASES = list(csv.DictReader(corpus, delimiter="\t"))


@pytest.fixture(scope="module")
def menu():
    with (API / "app/service/demo_menu.tsv").open(encoding="utf-8", newline="") as catalog:
        return tuple(
            MenuCandidate(
                id=UUID(int=index),
                names={lang: row[lang] for lang in ("en", "hi", "te", "ta", "kn")},
                aliases=tuple(row["romanized_aliases"].split("|")),
                category=row["category"],
                available=True,
            )
            for index, row in enumerate(csv.DictReader(catalog, delimiter="\t"), 1)
        )


def extract(text, candidates):
    return asyncio.run(
        RulesExtractor().extract(text, menu=candidates, lines=(), recent_confirmed_turns=())
    )


@pytest.mark.parametrize("case", CASES, ids=[f"{r['language']}-{i}" for i, r in enumerate(CASES)])
def test_first_order_golden(case, menu):
    parsed = extract(case["utterance"], menu)
    names = {item.id: item.names["en"] for item in menu}
    actual = []
    for op in parsed.operations:
        assert op.type == "add_item"
        label = f"{names[op.menu_item_id]}:{op.quantity}"
        actual.append(f"{label}:{op.instructions}" if op.instructions else label)
    assert "|".join(actual) == case["additions"], case["utterance"]
    assert "|".join(issue.code for issue in parsed.issues) == case["issues"], case["utterance"]


def test_alias_collision_and_availability_require_review(menu):
    a, b = menu[0:2]
    duplicated = tuple(item.model_copy(update={"aliases": ("chefs choice",)}) for item in (a, b))
    proposal = extract("one chefs choice", duplicated)
    assert proposal.operations == ()
    assert proposal.issues[0].code == "ambiguous"
    assert set(proposal.issues[0].candidate_menu_item_ids) == {a.id, b.id}
    unavailable = extract(a.names["en"], [a.model_copy(update={"available": False})])
    assert unavailable.operations == () and unavailable.issues[0].code == "unavailable"


def test_fuzzy_suggestions_or_unknown_fragments_never_create_an_order(menu):
    for utterance in ["chikn biriani", "chicken biryani unknown mystery", "", "  !!! "]:
        result = extract(utterance, menu)
        assert not result.operations and result.issues, utterance
