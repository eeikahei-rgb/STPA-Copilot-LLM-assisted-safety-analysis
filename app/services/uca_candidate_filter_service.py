# -*- coding: utf-8 -*-
"""Build a deterministic, evidence-ranked UCA candidate plan."""

import os

from dotenv import load_dotenv

from app.schemas.stpa import ControlAction, Hazard, MissionPhase, UCAType
from app.services.uca_hazard_association_service import (
    associate_hazards_with_action,
    has_explicit_sequence,
    has_explicit_unsafe_context,
    normalize_duration_subtype,
)

load_dotenv(override=True)


def environment_integer(name: str, default: int) -> int:
    try:
        return max(0, int(os.getenv(name, str(default))))
    except (TypeError, ValueError):
        return default


MAX_CANDIDATES_PER_CONTROL_ACTION = int(
    environment_integer("UCA_MAX_CANDIDATES_PER_ACTION", 16)
)
MAX_HAZARDS_PER_CONTROL_ACTION = int(
    environment_integer("UCA_MAX_HAZARDS_PER_ACTION", 3)
)
MAX_PHASES_PER_HAZARD = int(
    environment_integer("UCA_MAX_PHASES_PER_HAZARD", 2)
)

REQUESTED_UCA_TYPES = (
    "Provided",
    "Not Provided",
    "Wrong Timing or Order",
    "Applied Too Long or Stopped Too Soon",
)


def uca_type_from_name(name: str) -> UCAType | None:
    normalized = " ".join(
        str(name or "").strip().lower().replace("_", " ").replace("-", " ").split()
    )
    return {
        "provided": UCAType.PROVIDED,
        "not provided": UCAType.NOT_PROVIDED,
        "wrong timing or order": UCAType.WRONG_TIMING,
        "wrong timing": UCAType.WRONG_TIMING,
        "applied too long or stopped too soon": UCAType.APPLIED_TOO_LONG,
        "applied too long": UCAType.APPLIED_TOO_LONG,
        "stopped too soon": UCAType.APPLIED_TOO_LONG,
    }.get(normalized)


def normalized(value) -> str:
    return " ".join(str(value or "").replace("_", " ").lower().split())


def behavior_key(candidate: dict) -> tuple:
    return (
        str(candidate["control_action"].id),
        candidate["uca_type"].value,
        normalized(candidate.get("candidate_context_key")),
        normalized(candidate.get("timing_reference")),
        normalized(candidate.get("termination_condition")),
        str(candidate.get("duration_subtype") or ""),
    )


def merge_hazards(candidates: list[dict]) -> list[dict]:
    """Combines hazards for identical action behavior and phase."""
    grouped: dict[tuple, dict] = {}
    for candidate in candidates:
        phase = candidate.get("mission_phase")
        key = behavior_key(candidate) + (str(getattr(phase, "id", "") or ""),)
        existing = grouped.get(key)
        if existing is None:
            merged = dict(candidate)
            merged["hazards"] = [candidate["hazard"]]
            grouped[key] = merged
            continue
        hazard = candidate["hazard"]
        if all(str(item.id) != str(hazard.id) for item in existing["hazards"]):
            existing["hazards"].append(hazard)
    return list(grouped.values())


def select_balanced(candidates: list[dict], limit: int) -> list[dict]:
    """Select the strongest candidates without forcing UCA type quotas."""
    if limit <= 0 or not candidates:
        return []

    ranked = sorted(
        candidates,
        key=lambda item: (
            item.get("is_flagged", False),
            -float(item.get("lexical_relevance", 0.0)),
            item["uca_type"].value,
            normalized(item.get("candidate_context_key")),
        ),
    )
    filtered = [item for item in ranked if not item.get("is_flagged", False)]
    if not filtered:
        return []
    return filtered[:limit]

def build_uca_candidate_plan(
    system_description: str,
    control_actions: list[ControlAction],
    hazards: list[Hazard],
    mission_phases: list[MissionPhase],
) -> list[dict]:
    """Builds deterministic candidates for later LLM refinement."""
    if not control_actions or not hazards:
        return []

    hazards_by_id = {str(item.id): item for item in hazards}
    phases_by_id = {str(item.id): item for item in mission_phases or []}
    all_candidates: list[dict] = []

    for action in control_actions:
        action_candidates: list[dict] = []
        for requested_type in REQUESTED_UCA_TYPES:
            associations = associate_hazards_with_action(
                system_description=system_description,
                control_action=action,
                hazards=hazards,
                mission_phases=mission_phases,
                requested_uca_type=requested_type,
                max_hazards=MAX_HAZARDS_PER_CONTROL_ACTION,
                max_phases=MAX_PHASES_PER_HAZARD,
            )
            for association in associations:
                hazard = hazards_by_id.get(str(association.get("hazard_id") or ""))
                uca_type = uca_type_from_name(association.get("uca_type", ""))
                if hazard is None or uca_type is None:
                    continue

                timing = association.get("timing_reference")
                termination = association.get("termination_condition")
                subtype = normalize_duration_subtype(association.get("duration_subtype"))

                if (
                    uca_type == UCAType.PROVIDED
                    and has_explicit_sequence(timing, association.get("context_hint"))
                ):
                    uca_type = UCAType.WRONG_TIMING
                    timing = association.get("context_hint")
                    termination = None
                    subtype = None

                # --- REJECTION LOGIC ---
                is_flagged = False
                flagged_reason = ""

                if uca_type == UCAType.WRONG_TIMING and not has_explicit_sequence(
                    timing, association.get("context_hint")
                ):
                    is_flagged = True
                    flagged_reason = "Missing explicit sequence for WRONG_TIMING"

                if uca_type == UCAType.APPLIED_TOO_LONG and (
                    not termination or subtype is None
                ):
                    is_flagged = True
                    flagged_reason = "Missing termination condition or subtype for APPLIED_TOO_LONG"

                phase_ids = association.get("applicable_phase_ids") or []
                if mission_phases:
                    phases = [
                        phases_by_id[str(value)]
                        for value in phase_ids
                        if str(value) in phases_by_id
                    ] or [None]
                else:
                    phases = [None]

                for phase in phases:
                    phase_safe = (
                        uca_type == UCAType.PROVIDED
                        and phase is not None
                        and action_allowed_in_phase(action, phase, system_description)
                    )

                    if phase_safe and not has_explicit_unsafe_context(
                        f"{association.get('context_hint', '')} {association.get('association_reasoning', '')}"
                    ):
                        is_flagged = True
                        flagged_reason = "Phase-permitted action is safe/intended, not a UCA"

                    if (
                        phase_safe
                        and not has_explicit_sequence(timing, association.get("context_hint"))
                        and not association.get("termination_condition")
                    ):
                        is_flagged = True
                        flagged_reason = "Safe/expected provided action should be rejected"

                    action_candidates.append(
                        {
                            "control_action": action,
                            "hazard": hazard,
                            "uca_type": uca_type,
                            "mission_phase": phase,
                            "context_hint": association.get("context_hint", ""),
                            "candidate_context_key": association.get(
                                "candidate_context_key", ""
                            ),
                            "timing_reference": timing,
                            "termination_condition": termination,
                            "duration_subtype": subtype,
                            "association_reasoning": association.get(
                                "association_reasoning", ""
                            ),
                            "lexical_relevance": association.get(
                                "lexical_relevance", 0.0
                            ),
                            "is_flagged": is_flagged,
                            "flagged_reason": flagged_reason,
                        }
                    )

        merged = merge_hazards(action_candidates)
        selected = select_balanced(merged, MAX_CANDIDATES_PER_CONTROL_ACTION)
        all_candidates.extend(selected)
        print(
            f"{action.id, action.name}: {len(action_candidates)} deterministic candidates, "
            f"{len(selected)} selected"
        )

    print(f"Deterministic UCA candidate plan size: {len(all_candidates)}")
    return all_candidates
