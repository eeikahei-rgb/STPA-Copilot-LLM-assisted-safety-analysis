# -*- coding: utf-8 -*-
"""Reject newly generated UCAs that duplicate or closely resemble existing ones."""

import re

from app.schemas.stpa import UnsafeControlAction

JACCARD_THRESHOLD = 0.6
CONTAINMENT_THRESHOLD = 0.8
MIN_CONTAINMENT_TOKENS = 3

WORD_RE = re.compile(r"[a-z0-9]+")
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "that", "the", "this", "to", "when",
    "while", "with", "during", "state", "system", "module", "command",
    "cmd", "provides", "provide", "provided", "providing", "action",
    "control", "does",
}
NEGATIONS = {"not", "no", "never", "without"}


def stem(word: str) -> str:
    for suffix in ("ing", "ion", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[: -len(suffix)]
            break
    return word[:-1] if word.endswith("e") and len(word) > 4 else word


# Word pairs that make two otherwise similar UCAs describe different situations.
OPPOSITES = [
    ("enabled", "disabled"), ("active", "inactive"),
    ("moving", "stationary"), ("motion", "stationary"),
    ("early", "late"), ("before", "after"),
    ("engaged", "disengaged"), ("applied", "released"),
    ("start", "stop"), ("increase", "decrease"),
    ("open", "close"), ("uphill", "downhill"), ("forward", "reverse"),
]
OPPOSITE_OF: dict[str, set[str]] = {}
for left_word, right_word in OPPOSITES:
    left_stem, right_stem = stem(left_word), stem(right_word)
    OPPOSITE_OF.setdefault(left_stem, set()).add(right_stem)
    OPPOSITE_OF.setdefault(right_stem, set()).add(left_stem)


def content_tokens(uca: UnsafeControlAction) -> set[str]:
    text = " ".join(
        str(part or "")
        for part in (
            uca.refined_description or uca.description,
            uca.refined_context or uca.context_hint,
            uca.timing_reference,
            uca.termination_condition,
        )
    ).lower()
    action_words = set(WORD_RE.findall(str(uca.control_action_name or "").lower()))
    return {
        stem(word)
        for word in WORD_RE.findall(text)
        if word not in STOP_WORDS and word not in action_words
    }


def has_opposing_terms(left: set[str], right: set[str]) -> bool:
    only_left, only_right = left - right, right - left
    for word in only_left:
        if OPPOSITE_OF.get(word, set()) & only_right:
            return True
    return bool((left & NEGATIONS) ^ (right & NEGATIONS))


def enum_value(value) -> str:
    return str(getattr(value, "value", value) or "")


def is_similar_uca(
    candidate: UnsafeControlAction,
    existing: UnsafeControlAction,
) -> bool:
    if str(candidate.control_action_id) != str(existing.control_action_id):
        return False
    if enum_value(candidate.uca_type) != enum_value(existing.uca_type):
        return False
    if enum_value(candidate.duration_subtype) != enum_value(existing.duration_subtype):
        return False

    left, right = content_tokens(candidate), content_tokens(existing)
    if not left or not right:
        return False
    if has_opposing_terms(left, right):
        return False

    shared = len(left & right)
    if shared / len(left | right) >= JACCARD_THRESHOLD:
        return True
    smaller = min(len(left), len(right))
    return smaller >= MIN_CONTAINMENT_TOKENS and shared / smaller >= CONTAINMENT_THRESHOLD


def reject_similar_ucas(
    candidates: list[UnsafeControlAction],
    existing: list[UnsafeControlAction],
) -> tuple[list[UnsafeControlAction], list[UnsafeControlAction]]:
    """Return (kept, rejected); kept candidates also cannot resemble each other."""
    kept: list[UnsafeControlAction] = []
    rejected: list[UnsafeControlAction] = []
    for candidate in candidates:
        if any(is_similar_uca(candidate, other) for other in [*existing, *kept]):
            rejected.append(candidate)
        else:
            kept.append(candidate)
    return kept, rejected
