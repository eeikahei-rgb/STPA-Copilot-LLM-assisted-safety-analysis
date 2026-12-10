# -*- coding: utf-8 -*-
"""Create UCAs from the deterministic candidate plan or the LLM-backed generator."""

import os
import re

from app.schemas.stpa import (
    ControlStructure,
    Hazard,
    HazardReference,
    RefinementStatus,
    UnsafeControlAction,
    UCAType,
)
from app.services.uca_candidate_filter_service import build_uca_candidate_plan
from app.services.uca_llm_candidate_service import (
    generate_unsafe_control_actions as generate_llm_unsafe_control_actions,
)


def use_llm_uca_generation() -> bool:
    return os.getenv("USE_LLM_UCA_CANDIDATES", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def humanize_temporal_text(value: str | None) -> str:
    return " ".join(str(value or "").replace("_", " ").split()).strip()


def strip_temporal_connector(value: str | None) -> str:
    """Avoids output such as 'before before X' and 'after after X'."""
    text = humanize_temporal_text(value).rstrip("., ")
    return re.sub(
        r"^(?:before|after|when|while|during|until|once|following|prior to)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()


def controller_name(control_structure: ControlStructure, controller_id: str) -> str:
    return next(
        (
            controller.name
            for controller in control_structure.controllers
            if str(controller.id) == str(controller_id)
        ),
        str(controller_id or "The responsible controller"),
    )


def target_name(control_structure: ControlStructure, target_type: str, target_id: str) -> str:
    collection = (
        control_structure.controllers
        if target_type == "controller"
        else control_structure.controlled_processes
    )
    return next(
        (item.name for item in collection if str(item.id) == str(target_id)),
        str(target_id),
    )


def build_uca_description(
    source_controller_name: str,
    uca_type: UCAType | str,
    control_action_name: str,
    context: str,
    timing_reference: str | None = None,
    termination_condition: str | None = None,
    duration_subtype=None,
) -> str:
    context = str(context or "").strip().rstrip("., ")
    type_val = getattr(uca_type, "value", str(uca_type))
    subtype_val = getattr(duration_subtype, "value", str(duration_subtype or ""))

    if type_val in ("Not Provided", getattr(UCAType, "NOT_PROVIDED", "Not Provided")):
        text = f"{source_controller_name} does not provide '{control_action_name}' {context}"
    elif type_val in ("Wrong Timing or Order", getattr(UCAType, "WRONG_TIMING", "Wrong Timing or Order")):
        relation = humanize_temporal_text(timing_reference or context).rstrip("., ")
        text = f"{source_controller_name} provides '{control_action_name}' {relation}"
    elif type_val in (
        "Applied Too Long or Stopped Too Soon",
        getattr(UCAType, "APPLIED_TOO_LONG", "Applied Too Long or Stopped Too Soon"),
    ):
        boundary = strip_temporal_connector(termination_condition or context)
        if subtype_val == "stopped_too_soon":
            text = (
                f"{source_controller_name} stops providing "
                f"'{control_action_name}' before {boundary}"
            )
        else:
            text = (
                f"{source_controller_name} continues providing "
                f"'{control_action_name}' after {boundary}"
            )
    else:
        text = f"{source_controller_name} provides '{control_action_name}' {context}"
    return f"{text.strip().rstrip('.')}."


def normalized(value: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", str(value or "").lower())).strip()


def equivalence_key(uca: UnsafeControlAction) -> tuple[str, ...]:
    target_type = getattr(uca.target_type, "value", uca.target_type) or ""
    uca_type = getattr(uca.uca_type, "value", uca.uca_type) or ""
    subtype = getattr(uca.duration_subtype, "value", uca.duration_subtype) or ""
    return (
        str(uca.source_controller_id or ""),
        str(uca.control_action_id),
        str(target_type),
        str(uca.target_id or ""),
        str(uca_type),
        str(uca.mission_phase_id or ""),
        normalized(uca.candidate_context_key or uca.context_hint),
        normalized(uca.timing_reference),
        normalized(uca.termination_condition),
        str(subtype),
    )


def merge_duplicate_uca_candidates(
    ucas: list[UnsafeControlAction],
) -> list[UnsafeControlAction]:
    merged: dict[tuple[str, ...], UnsafeControlAction] = {}
    for uca in ucas:
        key = equivalence_key(uca)
        existing = merged.get(key)
        if existing is None:
            merged[key] = uca
            continue
        known = {str(item.id) for item in existing.related_hazards}
        for hazard in uca.related_hazards:
            if str(hazard.id) not in known:
                existing.related_hazards.append(hazard)
                known.add(str(hazard.id))
    result = list(merged.values())
    for index, uca in enumerate(result, 1):
        uca.id = f"UCA-{index}"
        if uca.related_hazards:
            first = uca.related_hazards[0]
            uca.related_hazard_id = first.id
            uca.related_hazard_description = first.description
    return result


def generate_unsafe_control_actions(
    system_description: str,
    control_structure: ControlStructure,
    hazards: list[Hazard],
) -> list[UnsafeControlAction]:
    if use_llm_uca_generation():
        try:
            llm_ucas = generate_llm_unsafe_control_actions(
                system_description=system_description,
                control_structure=control_structure,
                hazards=hazards,
            )
            if llm_ucas:
                print(f"LLM UCA generator returned {len(llm_ucas)} candidates.")
                return llm_ucas
        except Exception as error:
            print(f"LLM UCA generation failed; falling back to deterministic generator: {error}")

    plan = build_uca_candidate_plan(
        system_description=system_description,
        control_actions=control_structure.control_actions,
        hazards=hazards,
        mission_phases=control_structure.mission_phases,
    )
    ucas: list[UnsafeControlAction] = []
    for candidate in plan:
        action = candidate["control_action"]
        phase = candidate.get("mission_phase")
        candidate_hazards = candidate.get("hazards") or [candidate.get("hazard")]
        candidate_hazards = [item for item in candidate_hazards if item is not None]
        if not candidate_hazards:
            continue

        target_type = getattr(action.target_type, "value", action.target_type)
        timing_reference = candidate.get("timing_reference")
        termination_condition = candidate.get("termination_condition")
        duration_subtype = candidate.get("duration_subtype")
        context = str(candidate.get("context_hint") or "").strip()
        description = build_uca_description(
            source_controller_name=controller_name(
                control_structure, action.source_controller
            ),
            uca_type=candidate["uca_type"],
            control_action_name=action.name,
            context=context,
            timing_reference=timing_reference,
            termination_condition=termination_condition,
            duration_subtype=duration_subtype,
        )
        first_hazard = candidate_hazards[0]
        ucas.append(
            UnsafeControlAction(
                id=f"UCA-{len(ucas) + 1}",
                control_action_id=str(action.id),
                control_action_name=action.name,
                source_controller_id=str(action.source_controller),
                source_controller_name=controller_name(
                    control_structure, action.source_controller
                ),
                target_type=action.target_type,
                target_id=str(action.target_id),
                target_name=target_name(
                    control_structure, str(target_type), str(action.target_id)
                ),
                target_process_id=(
                    str(action.target_id)
                    if str(target_type) == "controlled_process"
                    else None
                ),
                target_process_name=(
                    target_name(
                        control_structure, str(target_type), str(action.target_id)
                    )
                    if str(target_type) == "controlled_process"
                    else None
                ),
                uca_type=candidate["uca_type"],
                mission_phase_id=str(phase.id) if phase is not None else None,
                mission_phase_name=phase.name if phase is not None else None,
                related_hazards=[
                    HazardReference(id=str(item.id), description=item.description)
                    for item in candidate_hazards
                ],
                related_hazard_id=str(first_hazard.id),
                related_hazard_description=first_hazard.description,
                description=description,
                context_hint=context,
                candidate_context_key=candidate.get("candidate_context_key"),
                unsafe_relationship=candidate.get("unsafe_relationship"),
                timing_reference=timing_reference,
                termination_condition=termination_condition,
                duration_subtype=duration_subtype,
                priority="Medium",
                filter_reason=candidate.get("association_reasoning"),
                refined_context=None,
                refined_description=None,
                refinement_rationale=None,
                refinement_status=RefinementStatus.PROVISIONAL,
                refinement_error=None,
            )
        )

    result = merge_duplicate_uca_candidates(ucas)
    print(f"Deterministic UCA merge before refinement: {len(ucas)} -> {len(result)}")
    return result


def merge_equivalent_ucas(
    ucas: list[UnsafeControlAction],
) -> list[UnsafeControlAction]:
    """Compatibility entry point. Uses the conservative deterministic key."""
    return merge_duplicate_uca_candidates(ucas)