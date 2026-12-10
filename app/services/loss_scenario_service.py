# -*- coding: utf-8 -*-

"""
Loss scenario generation service.

Generates deterministic STPA loss scenarios from UCAs.

This version does NOT depend on uca_filter_service.
It works directly from generated UCAs.
"""

from app.schemas.stpa import (
    UnsafeControlAction,
    LossScenario,
    UCAType,
    Hazard,
    Loss,
)


PRIORITY_ORDER = {
    "Unclassified": 0,
    "Low": 1,
    "Medium": 2,
    "High": 3,
    "Critical": 4,
}


def priority_value(
    priority: str | None
) -> int:
    """
    Converts priority text into numeric value.
    """

    if not priority:
        return PRIORITY_ORDER["Medium"]

    return PRIORITY_ORDER.get(
        priority,
        PRIORITY_ORDER["Medium"]
    )


def should_include_uca(
    uca: UnsafeControlAction,
    minimum_priority: str = "Medium"
) -> bool:
    """
    Determines whether loss scenarios should be generated for this UCA.
    """

    return priority_value(
        uca.priority
    ) >= priority_value(
        minimum_priority
    )


def generate_scenario_category(
    uca: UnsafeControlAction
) -> str:
    """
    Selects a loss scenario category based on UCA type.
    """

    if uca.uca_type == UCAType.NOT_PROVIDED:

        return "Control action not provided"

    if uca.uca_type == UCAType.PROVIDED:

        return "Unsafe control action provided"

    if uca.uca_type == UCAType.WRONG_TIMING:

        return "Incorrect timing or sequence"

    if uca.uca_type == UCAType.APPLIED_TOO_LONG:

        return "Control action duration problem"

    return "General control flaw"


def generate_possible_causes(
    uca: UnsafeControlAction
) -> list[str]:
    """
    Generates deterministic possible causes for a UCA.
    """

    action = uca.control_action_name
    phase = (
        uca.mission_phase_name
        or "the relevant mission phase"
    )

    if uca.uca_type == UCAType.NOT_PROVIDED:

        return [
            (
                f"The controller does not recognize that '{action}' "
                f"is required during '{phase}'."
            ),
            (
                "Required feedback or process-state information is missing, "
                "delayed, or incorrect."
            ),
            (
                "The control algorithm or operator procedure does not include "
                "the necessary condition for issuing the control action."
            ),
            (
                "The controller believes the system is already in a safe state "
                "when it is not."
            ),
        ]

    if uca.uca_type == UCAType.PROVIDED:

        return [
            (
                f"The controller provides '{action}' based on an incorrect "
                f"process model during '{phase}'."
            ),
            (
                "Feedback indicates a safe condition even though the actual "
                "controlled process state is unsafe."
            ),
            (
                "The control algorithm does not check all required safety "
                "preconditions before issuing the action."
            ),
            (
                "The operator or automation misinterprets system status, "
                "mode, or safety switch state."
            ),
        ]

    if uca.uca_type == UCAType.WRONG_TIMING:

        return [
            (
                f"'{action}' is issued before prerequisite system states, "
                f"feedback, or sequencing conditions are confirmed."
            ),
            (
                "The controller receives feedback too late or in the wrong "
                "order."
            ),
            (
                "Mode transitions during startup, normal operation, or shutdown "
                "are not coordinated correctly."
            ),
            (
                "Multiple controllers provide commands without clear precedence "
                "or sequencing rules."
            ),
        ]

    if uca.uca_type == UCAType.APPLIED_TOO_LONG:

        return [
            (
                f"'{action}' continues after the controlled process state has "
                f"changed and the action should stop."
            ),
            (
                "The controller does not receive feedback indicating that the "
                "action is no longer safe or required."
            ),
            (
                "The control algorithm lacks timeout, limit, or termination "
                "criteria."
            ),
            (
                "The actuator or controlled process continues responding after "
                "the command should have ended."
            ),
        ]

    return [
        "The controller has an incorrect or incomplete process model.",
        "Feedback is missing, delayed, or misleading.",
        "The control algorithm does not adequately enforce safety constraints.",
        "The controlled process responds differently than assumed.",
    ]


def generate_suggested_mitigations(
    uca: UnsafeControlAction
) -> list[str]:
    """
    Generates possible mitigations for the loss scenario.
    """

    action = uca.control_action_name

    return [
        (
            f"Define explicit safety preconditions for when '{action}' "
            f"may be provided."
        ),
        (
            "Improve feedback availability, timeliness, and validity checks."
        ),
        (
            "Add interlocks, guards, or supervisory checks for unsafe states."
        ),
        (
            "Define controller responsibilities, precedence rules, and mode "
            "transition logic clearly."
        ),
        (
            "Create verification and validation test cases for this UCA and "
            "its associated loss scenarios."
        ),
    ]


def generate_scenario_description(
    uca: UnsafeControlAction
) -> str:
    """
    Creates a loss scenario description from the UCA.
    """

    uca_text = (
        uca.refined_description
        or uca.description
        or "No UCA description available."
    )

    hazard = (
        uca.related_hazard_description
        or uca.related_hazard_id
        or "the associated hazard"
    )

    return (
        f"A loss scenario for {uca.id} may occur when the controller, "
        f"feedback path, control algorithm, actuator, or controlled process "
        f"conditions cause the following unsafe control action: {uca_text} "
        f"This may contribute to: {hazard}."
    )


def generate_loss_scenarios(
    ucas: list[UnsafeControlAction],
    hazards: list[Hazard],
    losses: list[Loss],
    minimum_priority: str = "Medium"
) -> list[LossScenario]:
    """
    Generates loss scenarios from UCAs.
    """

    scenarios: list[LossScenario] = []

    hazards_by_id = {
        str(hazard.id): hazard
        for hazard in hazards
    }

    losses_by_id = {
        str(loss.id): loss
        for loss in losses
    }

    included_ucas = [
        uca
        for uca in ucas
        if should_include_uca(
            uca,
            minimum_priority
        )
    ]

    for index, uca in enumerate(
        included_ucas,
        start=1,
    ):
        related_hazard = hazards_by_id.get(
            str(
                uca.related_hazard_id
                or ""
            )
        )

        related_loss_ids = []

        if related_hazard is not None:
            related_loss_ids = [
                str(loss_id)
                for loss_id in (
                    related_hazard.related_losses
                    or []
                )
                if str(loss_id) in losses_by_id
            ]

        related_loss_descriptions = [
            losses_by_id[loss_id].description
            for loss_id in related_loss_ids
        ]

        scenario = LossScenario(
            id=f"LS-{index}",

            source_uca_id=uca.id,

            source_uca_description=(
                getattr(
                    uca,
                    "refined_description",
                    None,
                )
                or uca.description
            ),

            control_action_id=(
                uca.control_action_id
            ),

            control_action_name=(
                uca.control_action_name
            ),

            related_hazard_id=(
                uca.related_hazard_id
            ),

            related_hazard_description=(
                uca.related_hazard_description
            ),

            related_loss_ids=(
                related_loss_ids
            ),

            related_loss_descriptions=(
                related_loss_descriptions
            ),

            scenario_category=(
                generate_scenario_category(uca)
            ),

            scenario_description=(
                generate_scenario_description(uca)
            ),

            possible_causes=(
                generate_possible_causes(uca)
            ),

            suggested_mitigations=(
                generate_suggested_mitigations(uca)
            ),

            priority=(
                uca.priority
                or "Medium"
            ),
        )

        scenarios.append(
            scenario
        )

    print(
        f"Generated loss scenarios: {len(scenarios)}"
    )

    return scenarios