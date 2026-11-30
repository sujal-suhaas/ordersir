"""Match explicit changes to lines in the current table session."""

import re

from app.service.draft_contract import ChangeQuantity, RemoveItem, ReplaceItem, SetInstructions


def match_change(text, menu, lines, recent, matcher, quantity, issue):
    def clean(words):
        return re.sub(r"^(?:the|a|one)\s+", "", words.strip())

    def fail(candidates=()):
        problem = issue("ambiguous", text, "Choose the order line and change to apply.")
        return problem.model_copy(
            update={"target_order_item_ids": tuple(l.target_order_item_id for l in candidates)}
        )

    def target(words):
        words = clean(words)
        if words in {"that", "it", "that item", "वह", "इसे", "అది", "దాన్ని"}:
            if len(lines) == 1:
                return list(lines)
            if recent:
                mentions = matcher.mentions(recent[-1].casefold().strip(" .!?।"))
                if mentions and len(mentions[-1].candidates) == 1:
                    return [l for l in lines if l.menu_item_id == mentions[-1].candidates[0].id]
            return list(lines)
        matches = matcher.mentions(words)
        if len(matches) == 1 and not matches[0].before and not matches[0].after:
            ids = {c.id for c in matches[0].candidates}
            return [l for l in lines if l.menu_item_id in ids]
        by_category = {m.id for m in menu if words.rstrip("s") == m.category.casefold().rstrip("s")}
        return [l for l in lines if l.menu_item_id in by_category]

    def parse_replace():
        for pattern in (
            r"(?:change|replace) (.+?) (?:to|with) (.+)",
            r"(.+?) (?:की जगह|की बजाए|के बजाय|ki jagah|ke badle) (.+?)(?: कर दो| कर दें| कर दीजिए| kar do)?",
            r"(.+?) (?:బదులు|badulu) (.+?)(?: ఇవ్వండి| ఇవ్వు| ivvandi)?",
        ):
            if match := re.fullmatch(pattern, text):
                return match.groups()

    for kind, pattern in [
        ("increment", r"(?:add )?(?:one more|another|एक और|ek aur|ఇంకో|inko) (.+)"),
        ("remove", r"(?:remove|cancel) (.+)"),
        ("remove", r"(.+?) (?:हटा दो|निकाल दो|hata do|తీసేయి|తీసేయండి|teeyandi)"),
        ("quantity", r"(?:set|change) (.+?) quantity to (.+)"),
        ("quantity", r"(.+?) (?:की )?मात्रा (.+?)(?: कर दो)?"),
        ("quantity", r"(.+?) పరిమాణం (.+)"),
        ("note", r"(?:set|change) (.+?) instructions? to (.+)"),
        ("note", r"(.+?) के लिए निर्देश (.+)"),
        ("note", r"(.+?) సూచనలు (.+)"),
    ]:
        match = re.fullmatch(pattern, text)
        if not match:
            continue
        found = target(match[1])
        if len(found) != 1:
            return fail(found)
        line = found[0]
        if kind == "remove":
            return RemoveItem(type="remove_item", target_order_item_id=line.target_order_item_id)
        if kind == "note":
            return SetInstructions(
                type="set_instructions",
                target_order_item_id=line.target_order_item_id,
                instructions=match[2],
            )
        count = line.quantity + 1 if kind == "increment" else quantity(match[2])
        if count is None or not 1 <= count <= 50:
            return issue("invalid_quantity", text, "Choose a whole quantity from 1 to 50.")
        return ChangeQuantity(
            type="change_quantity", target_order_item_id=line.target_order_item_id, quantity=count
        )
    pair = parse_replace()
    if not pair:
        return None
    old, new = pair
    found = target(old)
    choices = matcher.mentions(clean(new))
    if (
        len(found) != 1
        or len(choices) != 1
        or choices[0].before
        or choices[0].after
        or len(choices[0].candidates) != 1
    ):
        return fail(found)
    item = choices[0].candidates[0]
    if not item.available:
        return issue("unavailable", new, "Choose an available replacement.", [item])
    line = found[0]
    return ReplaceItem(
        type="replace_item",
        target_order_item_id=line.target_order_item_id,
        menu_item_id=item.id,
        quantity=line.quantity,
        instructions=line.instructions,
    )
