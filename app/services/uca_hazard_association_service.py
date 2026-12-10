# -*- coding: utf-8 -*-
"""Enhanced STPA UCA Hazard Association Service with Hybrid Semantic & Entity Matching."""

import re
from collections import Counter
from typing import Any

from app.schemas.stpa import ControlAction, Hazard, MissionPhase

UCA_TYPE_NAMES = (
    "Provided",
    "Not Provided",
    "Wrong Timing or Order",
    "Applied Too Long or Stopped Too Soon",
)

WORD_RE = re.compile(r"[a-z0-9]+")
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "is", "it", "of", "on", "or", "that", "the", "this", "to",
    "when", "while", "with", "system", "action", "hazard",
}

SEQUENCE_KEYWORDS = (
    "before", "after", "prior to", "following", "when", "while",
    "during", "until", "once", "earlier", "later", "too early",
    "too late", "out of order", "sequence", "precedes"
)

SEQUENCE_EVIDENCE_RE = re.compile(
    r"\b(?:before|after|prior to|following|once|until|too early|too late|"
    r"out of order|sequence|precedes|deadline|promptly|immediately)\b",
    re.IGNORECASE,
)
DURATION_EVIDENCE_RE = re.compile(
    r"\b(?:while|during|until|as long as|maintain|hold|continue|remains|"
    r"release|terminate|stop|timeout|duration|complete|completion)\b",
    re.IGNORECASE,
)
DURATION_BOUNDARY_RE = re.compile(
    r"\b(?:until|after|before|when|once|timeout|no longer|"
    r"intends? to|press(?:es|ing)?|change gear)\b",
    re.IGNORECASE,
)
OBLIGATION_EVIDENCE_RE = re.compile(
    r"\b(?:shall|must|required|needs to|need to|should|only if|unless)\b",
    re.IGNORECASE,
)


def has_explicit_sequence(
    timing_reference: str | None = None,
    context_hint: str | None = None,
) -> bool:
    """Checks if a candidate context or timing reference contains explicit sequence indicators."""
    combined_text = f"{timing_reference or ''} {context_hint or ''}".lower()
    return any(keyword in combined_text for keyword in SEQUENCE_KEYWORDS)


def has_explicit_unsafe_context(source_text: str) -> bool:
    """Strong unsafe-context check for safe/intended actions that are merely phase-permitted."""
    text = (source_text or "").lower()
    return any(
        token in text
        for token in (
            "not stationary",
            "driver intends to move",
            "roll or slip",
            "steep inclination",
            "before the required condition",
            "before driver",
            "after the required condition",
            "without confirming",
            "not ready",
            "without sufficient",
            "too early",
            "too late",
            "out of order",
        )
    )


def normalize_duration_subtype(value: Any) -> str | None:
    """Normalizes raw duration subtype inputs into standardized enum strings."""
    if not value:
        return None
    val_str = str(getattr(value, "value", value)).strip().lower().replace("-", "_").replace(" ", "_")
    if "long" in val_str or "applied" in val_str:
        return "applied_too_long"
    if "soon" in val_str or "stop" in val_str:
        return "stopped_too_soon"
    return None


def source_context_text(
    control_action: ControlAction,
    hazard: Hazard,
    phase: MissionPhase | None,
) -> str:
    return " ".join(
        (
            extract_field(control_action, "name"),
            extract_field(control_action, "description"),
            extract_field(hazard, "name"),
            extract_field(hazard, "description"),
            extract_field(phase, "name"),
            extract_field(phase, "description"),
        )
    )


def source_evidence_text(
    system_description: str,
    control_action: ControlAction,
    hazard: Hazard,
    phase: MissionPhase | None,
) -> str:
    return f"{system_description} {source_context_text(control_action, hazard, phase)}"


def action_documentation(
    system_description: str,
    control_action: ControlAction,
) -> str:
    """Extract the documented control-action block for type evidence."""
    action_name = extract_field(control_action, "name")
    match = re.search(
        rf"-\s*{re.escape(action_name)}\b(?P<block>.*?)(?=\n-\s+|\Z)",
        system_description,
        re.IGNORECASE | re.DOTALL,
    )
    return match.group("block") if match else " ".join(
        (
            extract_field(control_action, "name"),
            extract_field(control_action, "description"),
        )
    )


def type_evidence_score(uca_type: str, source_text: str) -> float | None:
    """Return evidence for a UCA type, or None when the type is unsupported."""
    if uca_type == "Wrong Timing or Order":
        return 1.0 if SEQUENCE_EVIDENCE_RE.search(source_text) else None
    if uca_type == "Applied Too Long or Stopped Too Soon":
        return (
            1.0
            if DURATION_EVIDENCE_RE.search(source_text)
            and DURATION_BOUNDARY_RE.search(source_text)
            else None
        )
    if uca_type == "Not Provided":
        return 1.0 if OBLIGATION_EVIDENCE_RE.search(source_text) else 0.5
    return 0.5


def action_allowed_in_phase(
    control_action: ControlAction,
    phase: MissionPhase | None,
    system_description: str = "",
) -> bool:
    """Reject actions contradicted by an explicit phase permission list."""
    phase_text = (
        f"{extract_field(phase, 'name')} "
        f"{extract_field(phase, 'description')}"
    )
    if not phase_text:
        return True

    permission_match = re.search(
        r"(?:permitted actions|authorized to issue|may issue)\s*:\s*(.+)",
        phase_text,
        re.IGNORECASE,
    )
    if not permission_match:
        action_name = extract_field(control_action, "name")
        action_block = re.search(
            rf"-\s*{re.escape(action_name)}\b(?P<block>.*?)(?=\n-\s+|\Z)",
            system_description,
            re.IGNORECASE | re.DOTALL,
        )
        applicable_match = re.search(
            r"applicable states:\s*(?P<states>.*)",
            action_block.group("block") if action_block else "",
            re.IGNORECASE,
        )
        if applicable_match:
            return extract_field(phase, "name").lower() in (
                applicable_match.group("states").lower()
            )

        return True

    action_name = extract_field(control_action, "name").lower()
    permitted = permission_match.group(1).lower()
    action_key = re.sub(r"\s+(?:cmd|command)\b", "", action_name)
    return action_name in permitted or action_key in permitted


def extract_field(item: Any, field_name: str, default: str = "") -> str:
    """Safely extract field values from Pydantic models or dicts."""
    if hasattr(item, field_name):
        val = getattr(item, field_name)
        return str(val or "")
    if isinstance(item, dict):
        return str(item.get(field_name, ""))
    return default


def tokens(value: str | None) -> Counter:
    words = WORD_RE.findall(str(value or "").lower())
    return Counter(word for word in words if word not in STOP_WORDS)


def jaccard_similarity(left_text: str, right_text: str) -> float:
    """Calculate token-based Jaccard similarity."""
    left_tokens = tokens(left_text)
    right_tokens = tokens(right_text)
    if not left_tokens or not right_tokens:
        return 0.0
    shared = sum((left_tokens & right_tokens).values())
    total = sum((left_tokens | right_tokens).values())
    return shared / total if total else 0.0


def calculate_association_score(
    control_action: ControlAction,
    hazard: Hazard,
) -> float:
    """
    Computes a weighted association score combining:
    1. Primary Title/Name Similarity (Weight: 0.5)
    2. Component / System Scope Overlap (Weight: 0.3)
    3. Full Model Lexical Similarity (Weight: 0.2)
    """
    ca_name = extract_field(control_action, "name")
    haz_name = extract_field(hazard, "name")
    
    ca_component = extract_field(control_action, "target_component")
    haz_component = extract_field(hazard, "affected_component")

    # 1. Primary Name Matching
    name_sim = jaccard_similarity(ca_name, haz_name)

    # 2. Component/Target Entity Match
    comp_sim = 1.0 if (ca_component and haz_component and ca_component.lower() in haz_component.lower()) else 0.0
    if not comp_sim and ca_component:
        comp_sim = jaccard_similarity(ca_component, haz_name)

    # 3. Overall Contextual Similarity
    ca_full = f"{ca_name} {extract_field(control_action, 'description')}"
    haz_full = f"{haz_name} {extract_field(hazard, 'description')}"
    full_sim = jaccard_similarity(ca_full, haz_full)

    # Weighted Combination
    final_score = (0.5 * name_sim) + (0.3 * comp_sim) + (0.2 * full_sim)
    return round(final_score, 4)


def rank_hazards(
    control_action: ControlAction,
    hazards: list[Hazard],
    min_score_threshold: float = 0.05,
) -> list[tuple[Hazard, float]]:
    """Ranks hazards based on weighted similarity score."""
    scored_hazards = [
        (hazard, calculate_association_score(control_action, hazard))
        for hazard in hazards
    ]
    # Filter candidates below minimum threshold if distinct matches exist
    filtered = [sh for sh in scored_hazards if sh[1] >= min_score_threshold]
    candidates = filtered if filtered else scored_hazards

    return sorted(
        candidates,
        key=lambda item: (item[1], str(getattr(item[0], "id", ""))),
        reverse=True,
    )


def rank_phases(
    control_action: ControlAction,
    hazard: Hazard,
    mission_phases: list[MissionPhase],
) -> list[MissionPhase]:
    """Ranks mission phases against combined Control Action and Hazard context."""
    query = f"{extract_field(control_action, 'name')} {extract_field(hazard, 'name')}"
    return sorted(
        mission_phases,
        key=lambda phase: (
            jaccard_similarity(query, f"{extract_field(phase, 'name')} {extract_field(phase, 'description')}"),
            str(getattr(phase, "id", "")),
        ),
        reverse=True,
    )


def context_fields(
    uca_type: str,
    phase: MissionPhase | None,
    duration_subtype: str = "applied_too_long",
) -> tuple[str, str | None, str | None, str | None]:
    phase_name = extract_field(phase, "name") if phase is not None else "the relevant operating state"

    if uca_type in ("Provided", "Not Provided"):
        return f"when the system is in '{phase_name}'", None, None, None

    if uca_type == "Wrong Timing or Order":
        reference = f"before '{phase_name}' is established"
        return reference, reference, None, None

    boundary = f"'{phase_name}' is completed"
    if duration_subtype == "stopped_too_soon":
        return f"before {boundary}", None, boundary, "stopped_too_soon"
    return f"after {boundary}", None, boundary, "applied_too_long"


def associate_hazards_with_action(
    system_description: str,
    control_action: ControlAction,
    hazards: list[Hazard],
    mission_phases: list[MissionPhase] | None = None,
    requested_uca_type: str | None = None,
    max_hazards: int | None = None,
    max_phases: int | None = None,
    score_threshold: float = 0.05,
) -> list[dict]:
    """Returns deterministic UCA candidate associations ranked by domain similarity."""
    hazards = hazards or []
    mission_phases = mission_phases or []
    max_hazards = len(hazards) if max_hazards is None else max(0, max_hazards)
    max_phases = max(1, len(mission_phases)) if max_phases is None else max(1, max_phases)

    requested_types = (requested_uca_type,) if requested_uca_type else UCA_TYPE_NAMES
    ranked_hazard_pairs = rank_hazards(control_action, hazards, min_score_threshold=score_threshold)[:max_hazards]

    associations: list[dict] = []

    for hazard, relevance_score in ranked_hazard_pairs:
        selected_phases = rank_phases(control_action, hazard, mission_phases)[:max_phases]
        
        for phase in selected_phases or [None]:
            phase_allows_action = action_allowed_in_phase(
                control_action,
                phase,
                system_description,
            )
            for uca_type in requested_types:
                if uca_type not in UCA_TYPE_NAMES:
                    continue
                if not phase_allows_action and uca_type != "Provided":
                    continue

                source_text = " ".join(
                    (
                        action_documentation(system_description, control_action),
                        extract_field(phase, "name"),
                        extract_field(phase, "description"),
                        extract_field(hazard, "description"),
                    )
                )
                type_evidence = type_evidence_score(uca_type, source_text)
                if not phase_allows_action and uca_type == "Provided":
                    type_evidence = 1.0
                if type_evidence is None:
                    continue

                system_relevance = jaccard_similarity(
                    source_context_text(control_action, hazard, phase),
                    system_description,
                )
                candidate_relevance = round(
                    (0.65 * relevance_score)
                    + (0.20 * system_relevance)
                    + (0.15 * type_evidence),
                    4,
                )
                
                subtypes = (
                    ["applied_too_long", "stopped_too_soon"]
                    if uca_type == "Applied Too Long or Stopped Too Soon"
                    else [None]
                )
                
                for subtype_choice in subtypes:
                    context, timing, termination, subtype = context_fields(
                        uca_type, phase, duration_subtype=subtype_choice or "applied_too_long"
                    )
                    phase_id = str(phase.id) if phase is not None else None
                    candidate_key_suffix = f"|{subtype}" if subtype else ""
                    
                    associations.append(
                        {
                            "hazard_id": str(hazard.id),
                            "uca_type": uca_type,
                            "applicable_phase_ids": [phase_id] if phase_id else [],
                            "context_hint": context,
                            "candidate_context_key": (
                                f"{phase_id or 'general'}|"
                                f"{uca_type.lower().replace(' ', '_')}"
                                f"{candidate_key_suffix}"
                            ),
                            "unsafe_relationship": (
                                "The candidate is retained as a deterministic STPA "
                                "hypothesis for LLM refinement and human review."
                            ),
                            "timing_reference": timing,
                            "termination_condition": termination,
                            "duration_subtype": subtype,
                            "association_reasoning": (
                                f"Action-hazard relevance: {relevance_score:.2f}; "
                                f"system evidence: {system_relevance:.2f}; "
                                f"UCA type evidence: {type_evidence:.2f}."
                            ),
                            "lexical_relevance": candidate_relevance,
                            "system_relevance": system_relevance,
                            "type_evidence": type_evidence,
                        }
                    )
    return associations