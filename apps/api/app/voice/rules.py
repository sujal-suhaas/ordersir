"""Conservative first-order extraction. Unknown words remain visible for waiter review."""

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from uuid import uuid4

from app.service.draft_contract import AddItem, DraftIssue, MenuCandidate, Proposal, SessionLine
from app.voice.changes import match_change


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().replace("’", "'").split())


NUMBER_GROUPS = (
    "zero शून्य sunya sunnā సున్నా",
    "one a an ek एक oka okati ఒక ఒకటి",
    "two do दो rendu రెండు",
    "three teen तीन moodu mudu మూడు",
    "four chaar char चार naalugu nalugu నాలుగు",
    "five paanch panch पाँच पांच aidu ఐదు",
    "six chhe छह aaru ఆరు",
    "seven saat सात edu ఏడు",
    "eight aath आठ enimidi ఎనిమిది",
    "nine nau नौ tommidi తొమ్మిది",
    "ten das दस padi పది",
    "eleven ग्यारह gyarah పదకొండు",
    "twelve बारह barah పన్నెండు",
    "thirteen तेरह పదమూడు",
    "fourteen चौदह పద్నాలుగు",
    "fifteen पंद्रह పదిహేను",
    "sixteen सोलह పదహారు",
    "seventeen सत्रह పదిహేడు",
    "eighteen अठारह పద్దెనిమిది",
    "nineteen उन्नीस పంతొమ్మిది",
)
NUMBERS = {word: i for i, group in enumerate(NUMBER_GROUPS) for word in group.split()}
for value, names in (
    (20, "twenty बीस ఇరవై"),
    (30, "thirty तीस ముప్పై"),
    (40, "forty चालीस నలభై"),
    (50, "fifty पचास యాభై"),
):
    NUMBERS.update(dict.fromkeys(names.split(), value))
for tens in ("twenty", "thirty", "forty"):
    for unit in range(1, 10):
        compound = f"{tens} {NUMBER_GROUPS[unit].split()[0]}"
        NUMBERS[compound] = NUMBERS[compound.replace(" ", "-")] = NUMBERS[tens] + unit

SPLIT = re.compile(r"\s*(?:[,;+&\n]|\s+(?:and|aur|और|और्|mariyu|మరియు)\s+)\s*", re.IGNORECASE)
PREFIX = re.compile(
    r"^(?:(?:i would like|i'd like|i want|can i have|please|give me|add|order|मुझे|कृपया|నాకు|dayachesi)\s+)+",
    re.IGNORECASE,
)
SUFFIX = re.compile(
    r"(?:\s+(?:please|thanks|चाहिए|दीजिए|देना|दीजिये|de do|dijiye|ivvandi|kavali|ఇవ్వండి|కావాలి))+$",
    re.IGNORECASE,
)
MEASURE = re.compile(
    r"(?:\s+(?:plates?|portions?|pieces?|cups?|servings?)(?:\s+of)?)$", re.IGNORECASE
)
CONTEXT = re.compile(
    r"(?:^|\s)(?:remove|replace|cancel|change|instead|another|one more|or|"
    r"की जगह|की बजाए|के बजाय|हटा|बदलो|एक और|या|badle|ki jagah|ek aur|"
    r"బదులు|మార్చు|తీసేయి|ఇంకో|లేదా|badulu|inko)(?:\s|$)",
    re.IGNORECASE,
)
NOTE = re.compile(
    r"^(?:no |without |with |extra |less |more |light |mild\b|spicy\b|बिना|कम |ज़्यादा |"
    r"ज्यादा |कम तीखा|bina |kam |कृपया बिना|కారం |తక్కువ |లేకుండా|అదనంగా |"
    r"kaaram |karam |takkuva |extra\b)",
    re.IGNORECASE,
)


def aliases_for(item: MenuCandidate):
    for alias in (*item.names.values(), *item.aliases):
        alias = normalized(alias)
        if alias:
            yield alias
        if alias.isascii() and alias[-1:].isalpha() and not alias.endswith("s"):
            yield alias + "s"


@dataclass(frozen=True)
class Mention:
    before: str
    after: str
    candidates: tuple[MenuCandidate, ...]


class MenuMatcher:
    """Exact whole-name matches create drafts. Partial/fuzzy matches only suggest choices."""

    def __init__(self, menu: tuple[MenuCandidate, ...]):
        self.aliases: dict[str, dict] = {}
        for item in menu:
            for alias in aliases_for(item):
                self.aliases.setdefault(alias, {})[item.id] = item
        alternatives = sorted(self.aliases, key=len, reverse=True)
        self.pattern = (
            re.compile(r"(?<!\S)(?:" + "|".join(map(re.escape, alternatives)) + r")(?!\S)")
            if alternatives
            else None
        )

    def mentions(self, text: str) -> list[Mention]:
        if not self.pattern:
            return []
        return [
            Mention(
                text[: m.start()].strip(),
                text[m.end() :].strip(),
                tuple(self.aliases[m[0]].values()),
            )
            for m in self.pattern.finditer(text)
        ]

    def suggestions(self, words: str) -> tuple[list[MenuCandidate], bool]:
        partial, fuzzy = {}, {}
        for alias, candidates in self.aliases.items():
            if f" {words} " in f" {alias} ":
                partial.update(candidates)
            elif len(words) >= 4 and SequenceMatcher(None, words, alias).ratio() >= 0.78:
                fuzzy.update(candidates)
        return (list(partial.values()), True) if partial else (list(fuzzy.values()), False)


def issue(code, mention, message, candidates=()):
    return DraftIssue(
        id=uuid4(),
        code=code,
        mention=mention or "(empty transcript)",
        message=message,
        candidate_menu_item_ids=tuple(item.id for item in candidates)[:3],
        target_order_item_ids=(),
    )


def quantity(raw: str) -> int | None:
    token = MEASURE.sub("", raw).strip()
    if re.fullmatch(r"[x×]\s*\d+", token):
        token = token[1:].strip()
    if re.fullmatch(r"[+-]?\d+", token):
        return int(token) if len(token) <= 6 else 0
    return NUMBERS.get(token)


def parse_clause(text: str, matcher: MenuMatcher):
    clause = SUFFIX.sub("", PREFIX.sub("", text)).strip()
    matches = matcher.mentions(clause)
    if not matches:
        words = clause.split(" ", 1)
        name = words[-1] if len(words) == 2 and quantity(words[0]) is not None else clause
        choices, partial = matcher.suggestions(name)
        if choices:
            return issue(
                "ambiguous" if partial else "low_confidence",
                text,
                "Choose the intended menu item.",
                choices,
            )
        return issue("off_menu", text, "Find this item on the menu or remove the mention.")
    if len(matches) != 1 or len(matches[0].candidates) != 1:
        choices = [item for match in matches for item in match.candidates]
        return issue("ambiguous", text, "Choose the dish and quantity for this mention.", choices)
    match = matches[0]
    item = match.candidates[0]
    if not item.available:
        return issue("unavailable", text, "This menu item is unavailable.", [item])
    count, instructions = 1, ""
    if match.before:
        count = quantity(match.before)
        if count is None:
            code = "invalid_quantity" if re.search(r"\d", match.before) else "low_confidence"
            return issue(code, text, "Check the requested item and quantity.", [item])
    if match.after:
        if NOTE.match(match.after):
            instructions = match.after
        elif not match.before and quantity(match.after) is not None:
            count = quantity(match.after)
        else:
            return issue("low_confidence", text, "Confirm the words following the dish.", [item])
    if not 1 <= count <= 50:
        return issue("invalid_quantity", text, "Choose a whole quantity from 1 to 50.", [item])
    return AddItem(type="add_item", menu_item_id=item.id, quantity=count, instructions=instructions)


class RulesExtractor:
    async def extract(
        self,
        text: str,
        *,
        menu: tuple[MenuCandidate, ...],
        lines: tuple[SessionLine, ...],
        recent_confirmed_turns: tuple[str, ...],
    ) -> Proposal:
        # Read contextual phrases before splitting conjunctions ("एक और" means "one more").
        matcher = MenuMatcher(menu)
        if lines:
            change = match_change(
                normalized(text).strip(" .!?।"),
                menu,
                lines,
                recent_confirmed_turns,
                matcher,
                quantity,
                issue,
            )
            if isinstance(change, DraftIssue):
                return Proposal(operations=(), issues=(change,))
            if change is not None:
                return Proposal(operations=(change,), issues=())
        if CONTEXT.search(normalized(text).strip(" .!?।")):
            return Proposal(
                operations=(),
                issues=(
                    issue("ambiguous", text, "Confirm which item or change the customer means."),
                ),
            )
        operations, issues = [], []
        previous_item = None
        for raw in SPLIT.split(unicodedata.normalize("NFKC", text)):
            clause = normalized(raw.strip(" \t\r\n.!?।"))
            if not clause:
                continue
            if previous_item is not None and NOTE.match(clause) and not matcher.mentions(clause):
                previous_item.instructions = ", ".join(
                    filter(None, [previous_item.instructions, clause])
                )
                continue
            result = parse_clause(clause, matcher)
            if isinstance(result, AddItem):
                operations.append(result)
                previous_item = result
            else:
                issues.append(result)
                previous_item = None
        if not operations and not issues:
            issues.append(issue("low_confidence", text.strip(), "Enter the customer's order."))
        return Proposal(operations=operations, issues=issues)
