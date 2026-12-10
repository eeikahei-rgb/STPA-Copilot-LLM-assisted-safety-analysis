# -*- coding: utf-8 -*-
"""
Created on Tue May 12 14:35:14 2026

@author: eeikahei
"""

import json

from app.schemas.stpa import (
    ControlStructure,
    MissionPhase,
    Controller,
    ControlledProcess,
    ControlAction,
    Feedback,
    FeedbackSourceType,
    Subsystem,
    Loss,
    Hazard,
    SystemConstraint,
)

from app.prompts.staged_extraction_prompts import (
    LOSS_PROMPT,
    HAZARD_PROMPT,
    SYSTEM_CONSTRAINT_PROMPT,
    MISSION_PHASE_PROMPT,
    CONTROLLER_PROMPT,
    CONTROLLED_PROCESS_PROMPT,
    SUBSYSTEM_PROMPT,
    CONTROL_ACTION_PROMPT,
    FEEDBACK_PROMPT,
)

from app.services.llm_json_service import (
    ask_llm_for_json,
)
from app.services.llm_metrics_service import tracked


def validate_items(
    items: list,
    model_class
) -> list:
    """
    Validates a list of dictionaries into Pydantic objects.
    """

    validated = []

    for item in items:
        try:
            try:
                validated.append(
                    model_class.model_validate(item)
                )
            except AttributeError:
                validated.append(
                    model_class(**item)
                )

        except Exception as error:
            print(f"Skipping invalid item for {model_class.__name__}: {item}")
            print(f"Validation error: {error}")

    return validated

def normalize_entity_name(
    name: str
) -> str:
    """
    Normalizes entity names for cross-stage duplicate detection.
    """

    return " ".join(
        (name or "")
        .strip()
        .lower()
        .replace("-", " ")
        .replace("_", " ")
        .split()
    )


def remove_controller_process_name_collisions(
    controllers,
    controlled_processes,
):
    """
    Removes controlled processes that repeat a controller name exactly.

    The controller list is treated as authoritative because it was
    extracted first. More specific role resolution can be added later.
    """

    controller_names = {
        normalize_entity_name(
            controller.name
        )
        for controller in controllers
        if getattr(
            controller,
            "name",
            None,
        )
    }

    valid_processes = []

    for process in controlled_processes:
        normalized_process_name = (
            normalize_entity_name(
                process.name
            )
        )

        if (
            normalized_process_name
            in controller_names
        ):
            print(
                "Removing controller/process name collision: "
                f"{process.name}"
            )
            continue

        valid_processes.append(
            process
        )

    return valid_processes


def resolve_process_controller_ids(
    processes: list[ControlledProcess],
    controllers: list[Controller],
) -> list[ControlledProcess]:
    """Keep only accepted controller IDs on each controlled process."""
    controller_ids = {str(controller.id) for controller in controllers}
    controller_ids_by_name = {
        normalize_entity_name(controller.name): str(controller.id)
        for controller in controllers
    }

    for process in processes:
        raw_ids = process.source_controller_id
        if isinstance(raw_ids, str):
            raw_ids = [raw_ids]

        resolved_ids = []
        for raw_id in raw_ids or []:
            value = str(raw_id).strip()
            controller_id = (
                value
                if value in controller_ids
                else controller_ids_by_name.get(normalize_entity_name(value))
            )
            if controller_id and controller_id not in resolved_ids:
                resolved_ids.append(controller_id)
            elif value:
                print(
                    f"Ignoring unknown controller reference '{value}' "
                    f"on controlled process {process.id}."
                )

        process.source_controller_id = resolved_ids

    return processes


def extract_mission_phases(
    system_description: str
) -> list[MissionPhase]:

    data = ask_llm_for_json(
        system_prompt=MISSION_PHASE_PROMPT,
        user_content=system_description,
        debug_label="Mission phases"
    )

    return validate_items(
        data.get("mission_phases") or data.get("items") or [],
        MissionPhase
    )


def extract_controllers(
    system_description: str
) -> list[Controller]:

    data = ask_llm_for_json(
        system_prompt=CONTROLLER_PROMPT,
        user_content=system_description,
        debug_label="Controllers"
    )

    return validate_items(
        data.get("controllers") or data.get("items") or [],
        Controller
    )


def extract_controlled_processes(
    system_description: str,
    controllers: list[Controller],
) -> list:
    """
    Extracts controlled processes while providing the accepted
    controller list to prevent duplicate controller/process roles.
    """

    process_context = {
        "system_description":
            system_description,

        "existing_controllers": [
            (
                controller.model_dump()
                if hasattr(
                    controller,
                    "model_dump",
                )
                else controller.dict()
            )
            for controller in controllers
        ],
    }

    data = ask_llm_for_json(
        system_prompt=(
            CONTROLLED_PROCESS_PROMPT
        ),
        user_content=json.dumps(
            process_context,
            indent=2,
        ),
        debug_label=(
            "Controlled processes"
        ),
    )

    raw_processes = (
        data.get(
            "controlled_processes"
        )
        or data.get(
            "processes"
        )
        or data.get(
            "items"
        )
        or []
    )

    controlled_processes = validate_items(
        raw_processes,
        ControlledProcess,
    )

    controlled_processes = remove_controller_process_name_collisions(
        controllers=controllers,
        controlled_processes=controlled_processes,
    )
    return resolve_process_controller_ids(
        processes=controlled_processes,
        controllers=controllers,
    )


def extract_subsystems(
    system_description: str,
    controllers: list[Controller],
    controlled_processes: list[ControlledProcess],
) -> list[Subsystem]:
    """Extract explicit subsystem boundaries and resolve members to accepted IDs."""
    context = {
        "system_description": system_description,
        "controllers": [controller.model_dump() for controller in controllers],
        "controlled_processes": [
            process.model_dump() for process in controlled_processes
        ],
    }
    data = ask_llm_for_json(
        system_prompt=SUBSYSTEM_PROMPT,
        user_content=json.dumps(context, indent=2),
        debug_label="Subsystems",
    )

    controller_ids = {str(controller.id) for controller in controllers}
    process_ids = {str(process.id) for process in controlled_processes}
    controller_ids_by_name = {
        normalize_entity_name(controller.name): str(controller.id)
        for controller in controllers
    }
    process_ids_by_name = {
        normalize_entity_name(process.name): str(process.id)
        for process in controlled_processes
    }

    normalized = []
    for index, subsystem in enumerate(data.get("subsystems") or [], start=1):
        if not isinstance(subsystem, dict):
            continue

        controller_references = subsystem.get("controller_ids") or []
        if isinstance(controller_references, str):
            controller_references = [controller_references]
        process_references = subsystem.get("controlled_process_ids") or []
        if isinstance(process_references, str):
            process_references = [process_references]

        member_controller_ids = []
        for value in controller_references:
            member_id = str(value).strip()
            resolved_id = (
                member_id
                if member_id in controller_ids
                else controller_ids_by_name.get(normalize_entity_name(member_id))
            )
            if resolved_id and resolved_id not in member_controller_ids:
                member_controller_ids.append(resolved_id)

        member_process_ids = []
        for value in process_references:
            member_id = str(value).strip()
            resolved_id = (
                member_id
                if member_id in process_ids
                else process_ids_by_name.get(normalize_entity_name(member_id))
            )
            if resolved_id and resolved_id not in member_process_ids:
                member_process_ids.append(resolved_id)

        if not member_controller_ids and not member_process_ids:
            continue

        normalized.append(
            {
                **subsystem,
                "id": str(subsystem.get("id") or f"SUB-{index}"),
                "controller_ids": member_controller_ids,
                "controlled_process_ids": member_process_ids,
            }
        )

    return validate_items(normalized, Subsystem)

OPPOSING_ACTION_PAIRS = (
    ("enable", "disable"),
    ("start", "stop"),
    ("open", "close"),
    ("engage", "disengage"),
    ("activate", "deactivate"),
    ("connect", "disconnect"),
    ("apply", "release"),
)


def normalize_action_tokens(value: str) -> list[str]:
    """Normalizes an action name for opposing-command detection."""
    normalized = str(value or "").lower()
    for separator in ("/", "\\", "-", "_", ",", ";", "(", ")"):
        normalized = normalized.replace(separator, " ")
    return normalized.split()


def split_opposing_control_actions(items: list[dict]) -> list[dict]:
    """Splits combined inverse commands and renumbers all actions."""
    result = []
    for source_item in items:
        item = dict(source_item)
        name = str(item.get("name") or "").strip()
        tokens = normalize_action_tokens(name)
        words = set(tokens)
        pair = next((pair for pair in OPPOSING_ACTION_PAIRS
                     if pair[0] in words and pair[1] in words), None)
        if pair is None:
            result.append(item)
            continue
        object_name = " ".join(
            token for token in tokens
            if token not in {pair[0], pair[1], "and", "or"}
        ).strip()
        if not object_name:
            print(f"Skipping ambiguous opposing control action: {name}")
            continue
        for verb in pair:
            split_item = dict(item)
            split_item["name"] = f"{verb.capitalize()} {object_name}"
            split_item["description"] = (
                f"The source controller {verb}s {object_name}."
            )
            result.append(split_item)
        print(
            f"Split opposing control action '{name}' into "
            f"'{pair[0].capitalize()} {object_name}' and "
            f"'{pair[1].capitalize()} {object_name}'."
        )
    for index, item in enumerate(result, start=1):
        item["id"] = f"CA-{index}"
    return result


def extract_control_actions(
    system_description: str,
    controllers: list[Controller],
    controlled_processes: list[ControlledProcess],
) -> list[ControlAction]:

    context = {
        "system_description": system_description,
        "controllers": [
            controller.model_dump()
            if hasattr(controller, "model_dump")
            else controller.dict()
            for controller in controllers
        ],
        "controlled_processes": [
            process.model_dump()
            if hasattr(process, "model_dump")
            else process.dict()
            for process in controlled_processes
        ],
    }

    data = ask_llm_for_json(
        system_prompt=CONTROL_ACTION_PROMPT,
        user_content=json.dumps(context, indent=2),
        debug_label="Control actions"
    )

    if {
        "name",
        "source_controller",
        "target_id",
    }.issubset(data):
        # The model returned one control-action object directly.
        raw_actions = [data]
    else:
        raw_actions = [
            *(data.get("control_actions") or []),
            *(data.get("control_actions_extended") or []),
            *(data.get("additional_control_actions") or []),
            *(data.get("actions") or []),
        ]
        if not raw_actions:
            raw_actions = data.get("items") or []

    # print(
    #     f"Control actions returned: {len(raw_actions)}; "
    #     f"response keys: {sorted(data)}"
    # )

    normalized_actions = [
        normalize_control_action_item(item)
        for item in raw_actions
        if isinstance(item, dict)
    ]

    normalized_actions = split_opposing_control_actions(
        normalized_actions
    )

    actions = validate_items(
        normalized_actions,
        ControlAction,
    )

    return filter_valid_control_actions(
        actions,
        controllers,
        controlled_processes
    )

def normalize_feedback_item(item: dict) -> dict:
    """Normalize canonical, legacy, and incomplete feedback objects."""
    normalized = dict(item)

    source_id = (
        normalized.get("source_id")
        or normalized.get("source_process")
        or normalized.get("source")
    )
    source_type = str(normalized.get("source_type") or "").strip().lower()

    allowed_types = {
        "controller",
        "controlled_process",
        "sensor",
        "operator",
        "environment",
        "external_system",
    }
    if source_type not in allowed_types:
        source_type = "sensor"

    if not source_id:
        source_id = normalized.get("name")
        if source_type in {"controller", "controlled_process"}:
            source_type = "sensor"

    normalized["source_id"] = source_id
    normalized["source_type"] = source_type
    normalized["description"] = str(
        normalized.get("description")
        or normalized.get("purpose")
        or normalized.get("observable_form")
        or normalized.get("name")
        or ""
    ).strip()

    normalized.pop("source_process", None)
    normalized.pop("source", None)
    return normalized


def resolve_feedback_references(
    items: list[dict],
    controllers: list[Controller],
    controlled_processes: list[ControlledProcess],
) -> list[dict]:
    """Resolve feedback source and target names to accepted entity IDs."""
    controller_ids = {str(item.id) for item in controllers}
    process_ids = {str(item.id) for item in controlled_processes}
    controller_names = {
        normalize_entity_name(item.name): str(item.id)
        for item in controllers
    }
    process_names = {
        normalize_entity_name(item.name): str(item.id)
        for item in controlled_processes
    }

    resolved = []
    for source in items:
        item = dict(source)
        target = str(item.get("target_controller") or "").strip()
        item["target_controller"] = (
            target
            if target in controller_ids
            else controller_names.get(normalize_entity_name(target), target)
        )

        source_id = str(item.get("source_id") or "").strip()
        source_key = normalize_entity_name(source_id)
        if source_id in controller_ids or source_key in controller_names:
            item["source_id"] = (
                source_id
                if source_id in controller_ids
                else controller_names[source_key]
            )
            item["source_type"] = "controller"
        elif source_id in process_ids or source_key in process_names:
            item["source_id"] = (
                source_id
                if source_id in process_ids
                else process_names[source_key]
            )
            item["source_type"] = "controlled_process"
        resolved.append(item)
    return resolved


def parse_feedback_section(system_description: str) -> list[dict]:
    """Parse explicit Markdown feedback entries without another LLM call."""
    lines = str(system_description or "").splitlines()
    section_start = None
    section_level = None

    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith("#"):
            continue
        level = len(stripped) - len(stripped.lstrip("#"))
        if stripped[level:].strip().casefold() in {"feedback", "feedback paths"}:
            section_start = index + 1
            section_level = level
            break

    if section_start is None:
        return []

    entries = []
    current = None
    field_map = {
        "feedback id": "id",
        "source type": "source_type",
        "source id": "source_id",
        "source process": "source_process",
        "target controller": "target_controller",
        "description": "description",
        "purpose": "purpose",
        "observable form": "observable_form",
    }

    for line in lines[section_start:]:
        stripped = line.strip()
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            if level <= section_level:
                break

        if stripped.startswith("- "):
            if current:
                entries.append(current)
            name = stripped[2:].strip()
            if ":" in name and name.split(":", 1)[0].strip().upper().startswith("F-"):
                _, name = name.split(":", 1)
            current = {"name": name.strip()}
            continue

        if current is None or ":" not in stripped:
            continue

        key, value = stripped.split(":", 1)
        canonical = field_map.get(key.strip().casefold())
        if canonical:
            current[canonical] = value.strip()

    if current:
        entries.append(current)

    for index, item in enumerate(entries, 1):
        item.setdefault("id", f"F-{index}")
        item.setdefault(
            "description",
            item.get("purpose") or item.get("observable_form") or item["name"],
        )
    return entries


def feedback_identity(item: dict) -> tuple[str, str, str]:
    return (
        normalize_entity_name(str(item.get("name") or "")),
        normalize_entity_name(str(item.get("source_id") or item.get("source_process") or "")),
        str(item.get("target_controller") or "").strip(),
    )


def extract_feedback_paths(
    system_description: str,
    controllers: list[Controller],
    controlled_processes: list[ControlledProcess],
    control_actions: list[ControlAction],
) -> list[Feedback]:
    context = {
        "system_description": system_description,
        "controllers": [
            item.model_dump() if hasattr(item, "model_dump") else item.dict()
            for item in controllers
        ],
        "controlled_processes": [
            item.model_dump() if hasattr(item, "model_dump") else item.dict()
            for item in controlled_processes
        ],
        "control_actions": [
            item.model_dump() if hasattr(item, "model_dump") else item.dict()
            for item in control_actions
        ],
    }

    data = ask_llm_for_json(
        system_prompt=FEEDBACK_PROMPT,
        user_content=json.dumps(context, indent=2),
        debug_label="Feedback paths",
    )


    if {
        "name",
        "source_type",
        "target_controller",
    }.issubset(data):
        raw_feedback = [data]
    else:
        raw_feedback = [
            *(data.get("feedback") or []),
            *(data.get("feedback_paths") or []),
            *(data.get("controller_information") or []),
        ]
        if not raw_feedback:
            raw_feedback = data.get("items") or []

    documented_feedback = parse_feedback_section(system_description)
    merged_feedback = {}
    for item in [*documented_feedback, *raw_feedback]:
        if not isinstance(item, dict):
            continue
        key = feedback_identity(item)
        existing = merged_feedback.get(key)
        if existing is None or len(str(item.get("description") or "")) > len(
            str(existing.get("description") or "")
        ):
            merged_feedback[key] = item
    raw_feedback = list(merged_feedback.values())

    normalized_feedback = [
        normalize_feedback_item(item)
        for item in raw_feedback
        if isinstance(item, dict)
    ]
    normalized_feedback = resolve_feedback_references(
        normalized_feedback,
        controllers,
        controlled_processes,
    )

    feedback = validate_items(normalized_feedback, Feedback)
    return feedback

def normalize_control_action_item(
    item: dict,
) -> dict:
    """Normalizes canonical and legacy control-action target fields."""
    normalized = dict(item)
    target_id = normalized.get("target_id")
    target_type = normalized.get("target_type")

    if not target_id and normalized.get("target_controller"):
        normalized["target_id"] = normalized["target_controller"]
        normalized["target_type"] = "controller"
    elif not target_id and normalized.get("target_process"):
        normalized["target_id"] = normalized["target_process"]
        normalized["target_type"] = "controlled_process"
    elif target_id and not target_type:
        target_text = str(target_id).strip()
        if target_text.startswith("C-"):
            normalized["target_type"] = "controller"
        elif target_text.startswith("P-"):
            normalized["target_type"] = "controlled_process"

    normalized.pop("target_process", None)
    normalized.pop("target_controller", None)
    return normalized


def filter_valid_control_actions(
    actions: list[ControlAction],
    controllers: list[Controller],
    controlled_processes: list[ControlledProcess],
) -> list:
    """
    Removes control actions with invalid source or target references.
    """

    controller_ids = {
        str(controller.id)
        for controller in controllers
    }

    process_ids = {
        str(process.id)
        for process in controlled_processes
    }

    valid_actions = []

    for action in actions:
        source_controller = str(
            action.source_controller
        )

        target_type = (
            action.target_type.value
            if hasattr(
                action.target_type,
                "value",
            )
            else str(action.target_type)
        )

        target_type = (
            target_type
            .strip()
            .lower()
        )

        target_id = str(
            action.target_id
        )

        if source_controller not in controller_ids:
            print(
                f"Skipping action {action.id}: "
                "unknown source controller "
                f"{action.source_controller}"
            )

            continue

        if (
            target_type == "controller"
            and target_id not in controller_ids
        ):
            print(
                f"Skipping action {action.id}: "
                "unknown target controller "
                f"{action.target_id}"
            )

            continue

        if (
            target_type == "controlled_process"
            and target_id not in process_ids
        ):
            print(
                f"Skipping action {action.id}: "
                "unknown target controlled process "
                f"{action.target_id}"
            )

            continue

        if target_type not in {
            "controller",
            "controlled_process",
        }:
            print(
                f"Skipping action {action.id}: "
                "unsupported target type "
                f"'{action.target_type}'"
            )

            continue

        valid_actions.append(
            action
        )

    return valid_actions

def normalize_control_action_targets(
    control_actions: list[ControlAction],
) -> list:
    """
    Provides legacy target fields from the canonical
    target_type and target_id fields.
    """

    for action in control_actions:

        target_type = (
            action.target_type.value
            if hasattr(action.target_type, "value")
            else str(action.target_type)
        )
        if target_type == "controlled_process":
            action.target_process = (
                action.target_id
            )

            action.target_controller = None

        elif target_type == "controller":
            action.target_controller = (
                action.target_id
            )

            action.target_process = None

    return control_actions


def filter_valid_feedback_paths(
    feedback_paths: list[Feedback],
    controllers: list[Controller],
    controlled_processes: list[ControlledProcess],
) -> list:
    """
    Removes feedback paths with invalid references.

    Controlled-process and controller sources must reference
    extracted entities. Operator, sensor, environment, and
    external-system sources may use documented names.
    """

    controller_ids = {
        str(controller.id)
        for controller in controllers
    }

    process_ids = {
        str(process.id)
        for process in controlled_processes
    }

    valid_feedback = []

    for feedback in feedback_paths:
        target_controller_id = str(
            feedback.target_controller
        )

        if (
            target_controller_id
            not in controller_ids
        ):
            print(
                f"Skipping feedback {feedback.id}: "
                "unknown target controller "
                f"{feedback.target_controller}"
            )

            continue

        source_type = (
            feedback.source_type.value
            if hasattr(
                feedback.source_type,
                "value",
            )
            else str(feedback.source_type)
        )

        source_type = (
            source_type
            .strip()
            .lower()
        )

        source_id = str(
            feedback.source_id
        ).strip()

        if not source_id:
            print(
                f"Skipping feedback {feedback.id}: "
                "source_id is empty."
            )

            continue

        if (
            source_type
            == FeedbackSourceType
            .CONTROLLED_PROCESS
            .value
            and source_id
            not in process_ids
        ):
            print(
                f"Skipping feedback {feedback.id}: "
                "unknown controlled-process source "
                f"{source_id}"
            )

            continue

        if (
            source_type
            == FeedbackSourceType
            .CONTROLLER
            .value
            and source_id
            not in controller_ids
        ):
            print(
                f"Skipping feedback {feedback.id}: "
                "unknown controller source "
                f"{source_id}"
            )

            continue

        # Named external information sources are allowed.
        if source_type not in {
            FeedbackSourceType
            .CONTROLLED_PROCESS
            .value,

            FeedbackSourceType
            .CONTROLLER
            .value,

            FeedbackSourceType
            .OPERATOR
            .value,

            FeedbackSourceType
            .SENSOR
            .value,

            FeedbackSourceType
            .ENVIRONMENT
            .value,

            FeedbackSourceType
            .EXTERNAL_SYSTEM
            .value,
        }:
            print(
                f"Skipping feedback {feedback.id}: "
                "unsupported source type "
                f"'{source_type}'."
            )

            continue

        valid_feedback.append(
            feedback
        )

    return valid_feedback

def extract_losses(
    system_description: str
) -> list[Loss]:
    """
    Extracts unacceptable losses from the system description using the LLM.
    """

    data = ask_llm_for_json(
        system_prompt=LOSS_PROMPT,
        user_content=system_description,
        debug_label="Losses",
        thinking=True,
    )

    return validate_items(
        data.get("losses", []),
        Loss
    )

def extract_hazards(
    system_description: str,
    losses: list[Loss]
) -> list[Hazard]:
    """
    Extracts system-level hazards from the system description and losses.
    """

    loss_context = {
        "system_description": system_description,
        "losses": [
            loss.model_dump()
            if hasattr(loss, "model_dump")
            else loss.dict()
            for loss in losses
        ]
    }

    data = ask_llm_for_json(
    system_prompt=HAZARD_PROMPT,
    user_content=json.dumps(
        loss_context,
        indent=2
    ),
    debug_label="Hazards",
    thinking=True,
    )

    raw_hazards = (
    data.get("hazards")
    or data.get("items")
    or []
    )

    hazards = validate_items(
    raw_hazards,
    Hazard
    )

    return filter_valid_hazards(
        hazards,
        losses
    )


def extract_system_constraints(
    system_description: str,
    hazards: list[Hazard],
) -> list[SystemConstraint]:
    """Derive traceable system-level constraints from accepted hazards."""
    if not hazards:
        return []

    hazard_ids = {str(hazard.id) for hazard in hazards}
    data = ask_llm_for_json(
        system_prompt=SYSTEM_CONSTRAINT_PROMPT,
        user_content=json.dumps(
            {
                "system_description": system_description,
                "hazards": [
                    {
                        "id": hazard.id,
                        "description": hazard.description,
                    }
                    for hazard in hazards
                ],
            },
            indent=2,
        ),
        debug_label="System constraints",
        thinking=True,
    )
    raw_constraints = data.get("system_constraints") or data.get("items") or []
    constraints = validate_items(raw_constraints, SystemConstraint)

    accepted: list[SystemConstraint] = []
    for constraint in constraints:
        constraint.related_hazards = list(dict.fromkeys(
            str(hazard_id)
            for hazard_id in constraint.related_hazards
            if str(hazard_id) in hazard_ids
        ))
        if not constraint.related_hazards:
            continue
        constraint.id = f"SSC-{len(accepted) + 1}"
        accepted.append(constraint)

    return accepted

def filter_valid_hazards(
    hazards: list[Hazard],
    losses: list[Loss]
) -> list[Hazard]:
    """
    Removes invalid loss references from hazards.
    Keeps hazards only if they reference at least one existing loss.
    """

    loss_ids = {
        loss.id
        for loss in losses
    }

    valid_hazards = []

    for hazard in hazards:
        valid_related_losses = [
            loss_id for loss_id in hazard.related_losses
            if loss_id in loss_ids
        ]

        if not valid_related_losses:
            print(
                f"Skipping hazard {hazard.id}: no valid related loss IDs."
            )
            continue

        hazard.related_losses = valid_related_losses
        valid_hazards.append(hazard)

    return valid_hazards

@tracked("Control structure extraction")
def extract_control_structure_staged(
    system_description: str
) -> ControlStructure:
    """
    Staged LLM extraction pipeline.

    Steps:
        1. Mission phases
        2. Controllers
        3. Controlled processes
        4. Control actions
        5. Feedback
        6. Assemble ControlStructure
    """
    print("\nStarting staged LLM extraction...\n")

    mission_phases = extract_mission_phases(
        system_description
    )

    controllers = extract_controllers(
        system_description
    )

    controlled_processes = (
        extract_controlled_processes(
            system_description=(
                system_description
            ),
            controllers=controllers,
        )
    )

    subsystems = extract_subsystems(
        system_description=system_description,
        controllers=controllers,
        controlled_processes=controlled_processes,
    )

    control_actions = extract_control_actions(
        system_description=(
            system_description
        ),
        controllers=controllers,
        controlled_processes=(
            controlled_processes
        ),
    )

    control_actions = normalize_control_action_targets(control_actions)
    feedback_paths = extract_feedback_paths(
        system_description=(
            system_description
        ),
        controllers=controllers,
        controlled_processes=(
            controlled_processes
        ),
        control_actions=control_actions,
    )

    feedback_paths = (
        filter_valid_feedback_paths(
            feedback_paths=feedback_paths,
            controllers=controllers,
            controlled_processes=(
                controlled_processes
            ),
        )
    )

    print(
        "\nStaged LLM extraction completed.\n"
    )

    return ControlStructure(
        mission_phases=mission_phases,
        controllers=controllers,
        controlled_processes=(
            controlled_processes
        ),
        control_actions=control_actions,
        feedback=feedback_paths,
        subsystems=subsystems,
    )