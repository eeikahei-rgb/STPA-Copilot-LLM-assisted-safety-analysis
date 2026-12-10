# -*- coding: utf-8 -*-

"""
Validation of STPA control-structure references.
"""

from app.schemas.stpa import ControlStructure


VALID_ACTION_TARGET_TYPES = {
    "controller",
    "controlled_process",
}

VALID_FEEDBACK_SOURCE_TYPES = {
    "controller",
    "controlled_process",
    "operator",
    "sensor",
    "environment",
    "external_system",
}


def enum_value(value) -> str:
    """
    Converts an Enum member or string into a normalized string.
    """

    if hasattr(value, "value"):
        value = value.value

    return str(value or "").strip().lower()


def validate_control_structure(
    control_structure: ControlStructure,
) -> list:
    """
    Validates control-action and feedback references.

    Internal controller and controlled-process sources must
    reference extracted entities. External information sources
    require only a non-empty source identifier.
    """

    issues: list[str] = []

    controller_ids = {
        str(controller.id)
        for controller in control_structure.controllers
    }

    process_ids = {
        str(process.id)
        for process in control_structure.controlled_processes
    }

    # -----------------------------------------------------
    # Validate control actions
    # -----------------------------------------------------

    for action in control_structure.control_actions:
        source_controller = str(
            action.source_controller or ""
        )

        if source_controller not in controller_ids:
            issues.append(
                f"Control action {action.id} references "
                f"unknown source controller: "
                f"{action.source_controller}"
            )

        target_type = enum_value(
            action.target_type
        )

        target_id = str(
            action.target_id or ""
        ).strip()

        if target_type not in VALID_ACTION_TARGET_TYPES:
            issues.append(
                f"Control action {action.id} has "
                f"unsupported target type: "
                f"{action.target_type}"
            )

            continue

        if not target_id:
            issues.append(
                f"Control action {action.id} has no target."
            )

            continue

        if (
            target_type == "controlled_process"
            and target_id not in process_ids
        ):
            issues.append(
                f"Control action {action.id} references "
                f"unknown controlled process: {target_id}"
            )

        elif (
            target_type == "controller"
            and target_id not in controller_ids
        ):
            issues.append(
                f"Control action {action.id} references "
                f"unknown target controller: {target_id}"
            )

    # -----------------------------------------------------
    # Validate feedback and controller information
    # -----------------------------------------------------

    for feedback in control_structure.feedback:
        source_type = enum_value(
            feedback.source_type
        )

        source_id = str(
            feedback.source_id or ""
        ).strip()

        target_controller = str(
            feedback.target_controller or ""
        )

        if source_type not in VALID_FEEDBACK_SOURCE_TYPES:
            issues.append(
                f"Feedback {feedback.id} has unsupported "
                f"source type: {feedback.source_type}"
            )

            continue

        if not source_id:
            issues.append(
                f"Feedback {feedback.id} has no source."
            )

            continue

        if (
            source_type == "controlled_process"
            and source_id not in process_ids
        ):
            issues.append(
                f"Feedback {feedback.id} references "
                f"unknown controlled process: {source_id}"
            )

        elif (
            source_type == "controller"
            and source_id not in controller_ids
        ):
            issues.append(
                f"Feedback {feedback.id} references "
                f"unknown source controller: {source_id}"
            )

        # operator, sensor, environment, and external_system
        # use documented source names rather than internal IDs.

        if target_controller not in controller_ids:
            issues.append(
                f"Feedback {feedback.id} references "
                f"unknown target controller: "
                f"{feedback.target_controller}"
            )

    # -----------------------------------------------------
    # Check controller completeness
    # -----------------------------------------------------

    for controller in control_structure.controllers:
        controller_id = str(
            controller.id
        )

        has_control_action = any(
            str(action.source_controller)
            == controller_id
            for action in control_structure.control_actions
        )

        has_feedback = any(
            str(feedback.target_controller)
            == controller_id
            for feedback in control_structure.feedback
        )

        if not has_control_action:
            issues.append(
                f"Controller {controller.name} "
                "has no control actions."
            )

        if not has_feedback:
            issues.append(
                f"Controller {controller.name} "
                "has no feedback or controller information."
            )

    return issues