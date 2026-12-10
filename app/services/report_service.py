# -*- coding: utf-8 -*-
"""
Created on Tue May 12 12:07:27 2026

@author: eeikahei
"""

import os
from dotenv import load_dotenv

load_dotenv(override=True)

from app.schemas.stpa import (
    STPAProject,
    FullSTPAReport,
    STPASummary,
    UnsafeControlAction,
)


from app.services.validation_service import (
    validate_control_structure,
)

from app.services.uca_service import (
    generate_unsafe_control_actions,
)


from app.services.loss_scenario_service import (
    generate_loss_scenarios,
)

from app.services.staged_extraction_service import (
    extract_control_structure_staged,
    extract_losses,
    extract_hazards,
    extract_system_constraints,
)

from app.services.uca_scoring_service import (
    score_ucas_with_llm,
)

from app.services.loss_scenario_refinement_service import (
    refine_loss_scenarios_with_llm,
)


def environment_flag(name: str, default: bool = False) -> bool:
    default_value = "true" if default else "false"
    return os.getenv(name, default_value).strip().lower() in {
        "true",
        "1",
        "yes",
        "on",
    }


def environment_integer(name: str, default: int) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        print(f"Invalid {name} value '{raw_value}'. Using {default}.")
        return default
    return max(0, value)


def generate_full_stpa_report(
    project: STPAProject,
    minimum_priority: str = "Low",
) -> FullSTPAReport:
    """
    Runs the complete STPA analysis pipeline.

    This version is robust:
    - uses user-provided losses if available
    - otherwise extracts losses with LLM
    - uses user-provided hazards if available
    - otherwise extracts hazards with LLM
    - continues gracefully if hazard extraction fails
    """

    print("\n==============================")
    print("Starting full STPA report")
    print("==============================\n")

    # -------------------------------------------------
    # 1. Extract control structure
    # -------------------------------------------------

    print("Step 1: Extracting control structure...")

    control_structure = extract_control_structure_staged(
        project.system_description
    )

    print("Step 1 complete.")

    # -------------------------------------------------
    # 2. Validate control structure
    # -------------------------------------------------

    print("Step 2: Validating control structure...")

    validation_issues = validate_control_structure(
        control_structure
    )

    print(f"Step 2 complete. Validation issues: {len(validation_issues)}")

    # -------------------------------------------------
    # 3. Loss handling
    # -------------------------------------------------

    print("Step 3: Handling losses...")

    losses = []

    if project.losses:
        print("Using user-provided losses.")
        losses = project.losses

    else:
        try:
            print("No losses provided. Extracting losses with LLM...")

            losses = extract_losses(
                project.system_description
            )

            print(f"Extracted losses: {len(losses)}")
            if not losses:
                validation_issues.append(
                    "Automatic loss extraction returned no losses."
                )

        except Exception as error:
            print("LLM loss extraction failed.")
            print(error)

            losses = []

            validation_issues.append(
                "No losses were provided and automatic loss extraction failed."
            )

    print("Step 3 complete.")

    # -------------------------------------------------
    # 4. Hazard handling
    # -------------------------------------------------

    print("Step 4: Handling hazards...")

    hazards = []

    if project.hazards:
        print("Using user-provided hazards.")
        hazards = project.hazards

    else:
        try:
            if losses:
                print("No hazards provided. Extracting hazards with LLM...")

                hazards = extract_hazards(
                    project.system_description,
                    losses
                )

                print(f"Extracted hazards: {len(hazards)}")
                if not hazards:
                    validation_issues.append(
                        "Automatic hazard extraction returned no hazards."
                    )

            else:
                print("No losses available, cannot extract hazards.")

                hazards = []

                validation_issues.append(
                    "No hazards were provided and hazards could not be extracted because no losses are available."
                )

        except Exception as error:
            print("LLM hazard extraction failed.")
            print(error)

            hazards = []

            validation_issues.append(
                "No hazards were provided and automatic hazard extraction failed."
            )

    print("Step 4 complete.")

    print("Step 4b: Deriving system constraints from hazards...")
    try:
        system_constraints = extract_system_constraints(
            project.system_description,
            hazards,
        )
    except Exception as error:
        print("System constraint extraction failed.")
        print(error)
        system_constraints = []
        validation_issues.append(
            "Automatic system safety constraint extraction failed."
        )
    print(f"Step 4b complete. System constraints: {len(system_constraints)}")

        # -------------------------------------------------
    # 5. Generate and deterministically merge UCAs
    # -------------------------------------------------

    print(
        "Step 5: Generating UCAs from candidate plan..."
    )

    candidate_ucas = (
        generate_unsafe_control_actions(
            system_description=(
                project.system_description
            ),
            control_structure=control_structure,
            hazards=hazards,
        )
        if hazards
        else []
    )

    if hazards and not candidate_ucas:
        validation_issues.append(
            "No UCA candidates were generated from the available hazards."
        )

    print(
        "Step 5 complete. "
        f"Generated {len(candidate_ucas)} UCA candidates."
    )

    # Candidate-service output proceeds directly to analysis and review.
    use_uca_scoring = environment_flag(
        "USE_LLM_UCA_SCORING",
        default=False,
    )

    analysis_ucas = [
        uca for uca in candidate_ucas
        if getattr(
            getattr(uca, "candidate_validation_status", None),
            "value",
            getattr(uca, "candidate_validation_status", None),
        ) != "rejected"
    ]
    rejected_ucas = [
        uca for uca in candidate_ucas if uca not in analysis_ucas
    ]

    if use_uca_scoring and analysis_ucas:
        print("Step 6: Scoring generated UCAs with LLM...")
        analysis_ucas = score_ucas_with_llm(analysis_ucas)
        scored_count = sum(
            uca.llm_severity is not None
            for uca in analysis_ucas
        )
        print(
            "Step 6b complete. "
            f"Scored {scored_count}/{len(analysis_ucas)} UCAs."
        )
    else:
        print(
            "Step 6: LLM UCA scoring disabled "
            "or no UCAs are available."
        )

    rejected_ucas = [uca for uca in candidate_ucas if uca not in analysis_ucas]
    unsupported_ucas: list[UnsafeControlAction] = []
    failed_ucas: list[UnsafeControlAction] = []
    unattempted_ucas: list[UnsafeControlAction] = []

    print(f"Step 6 complete. Final UCAs: {len(analysis_ucas)}.")

    # -------------------------------------------------
    # 7. Generate loss scenarios
    # -------------------------------------------------

    print("Step 8: Generating loss scenarios...")

    loss_scenarios = generate_loss_scenarios(
        ucas=analysis_ucas,
        hazards=hazards,
        losses=losses,
        minimum_priority=minimum_priority,
    )

    use_scenario_refinement = environment_flag(
    "USE_LLM_LOSS_SCENARIO_REFINEMENT",
    default=False,
    )

    if use_scenario_refinement:

        print(
            "Step 8b: Refining loss scenarios with LLM..."
        )

        max_scenarios_to_refine = (
            environment_integer(
                "MAX_LOSS_SCENARIOS_TO_REFINE",
                30,
            )
        )

        loss_scenarios = (
            refine_loss_scenarios_with_llm(
                system_description=(
                    project.system_description
                ),
                scenarios=(
                    loss_scenarios
                ),
                ucas=analysis_ucas,
                max_scenarios=(
                    max_scenarios_to_refine
                ),
            )
        )

        refined_scenario_count = sum(
            1
            for scenario
            in loss_scenarios
            if getattr(
                scenario,
                "refined_scenario_description",
                None,
            )
        )

        print(
            f"Step 8b complete. Refined "
            f"{refined_scenario_count}/"
            f"{len(loss_scenarios)} scenarios."
        )

    else:

        print(
            "Step 8b: Loss-scenario "
            "refinement disabled."
        )

    #print(f"Generated loss scenarios: {len(loss_scenarios)}")

    # -------------------------------------------------
    # 9. Summary
    # -------------------------------------------------
    summary = STPASummary(
        total_mission_phases=len(
            control_structure.mission_phases
        ),
        total_controllers=len(
            control_structure.controllers
        ),
        total_controlled_processes=len(
            control_structure.controlled_processes
        ),
        total_control_actions=len(
            control_structure.control_actions
        ),
        total_feedback_paths=len(
            control_structure.feedback
        ),
        total_validation_issues=len(
            validation_issues
        ),
        total_uca_candidates=len(candidate_ucas),
        total_ucas=len(analysis_ucas),
        accepted_ucas=len(analysis_ucas),
        rejected_uca_candidates=len(rejected_ucas),
        pending_uca_candidates=sum(
            str(uca.review_status).casefold() == "pending"
            for uca in analysis_ucas
        ),
        refined_ucas=0,
        provisional_ucas=len(analysis_ucas),
        failed_uca_refinements=0,
        unsupported_uca_refinements=0,
        attempted_uca_refinements=0,
        refinement_limit=0,
        refinement_complete=True,
        critical_priority_ucas=sum(
            uca.priority == "Critical"
            for uca in analysis_ucas
        ),
        high_priority_ucas=sum(
            uca.priority == "High"
            for uca in analysis_ucas
        ),
        medium_priority_ucas=sum(
            uca.priority == "Medium"
            for uca in analysis_ucas
        ),
        low_priority_ucas=sum(
            uca.priority == "Low"
            for uca in analysis_ucas
        ),
        total_safety_constraints=0,
        total_system_constraints=len(system_constraints),
        total_loss_scenarios=len(
            loss_scenarios
        ),
        minimum_priority=minimum_priority,
    )

    # -------------------------------------------------
    # 10. Build report
    # -------------------------------------------------

    report = FullSTPAReport(
        project_id=project.id,
        project_name=project.name,
        system_description=project.system_description,

        losses=losses,
        hazards=hazards,

        control_structure=control_structure,
        validation_issues=validation_issues,

        unsafe_control_actions=analysis_ucas,
        unsupported_uca_candidates=unsupported_ucas,
        failed_uca_candidates=failed_ucas,
        unattempted_uca_candidates=unattempted_ucas,
        rejected_uca_candidates=rejected_ucas,
        rejected_unsafe_control_actions=[],
        system_constraints=system_constraints,
        loss_scenarios=loss_scenarios,

        summary=summary,
    )

    print("\n==============================")
    print("Full STPA report complete")
    print("==============================\n")

    return report