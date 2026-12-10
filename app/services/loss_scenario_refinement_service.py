# -*- coding: utf-8 -*-

"""
LLM refinement service for STPA loss scenarios.

Original deterministic scenarios are preserved.
Refined text and lists are stored separately.
"""

import json

from app.prompts.loss_scenario_refinement_prompt import (
    LOSS_SCENARIO_REFINEMENT_PROMPT,
)

from app.schemas.stpa import (
    LossScenario,
    UnsafeControlAction,
)

from app.services.llm_json_service import (
    ask_llm_for_json,
)


COMPACT_OUTPUT_RULES = """

Return one complete JSON object only:
{
  "refined_scenario_description": "One concise sentence, maximum 60 words",
  "refined_possible_causes": ["Cause 1", "Cause 2", "Cause 3"],
  "refined_suggested_mitigations": ["Mitigation 1", "Mitigation 2", "Mitigation 3"],
  "refinement_rationale": "One concise sentence, maximum 35 words"
}
Return exactly 2 or 3 causes and exactly 2 or 3 mitigations.
Each cause and mitigation must be one sentence of at most 25 words.
Do not repeat input data, IDs, or deterministic text unnecessarily.
Do not use Markdown. Finish and close the JSON object.
"""


def model_to_dict(
    item
) -> dict:
    """
    Converts Pydantic v1 or v2 objects into dictionaries.
    """

    if hasattr(item, "model_dump"):
        return item.model_dump()

    if hasattr(item, "dict"):
        return item.dict()

    return {
        "value": str(item)
    }


def compact_scenario_payload(
    scenario: LossScenario,
    source_uca: UnsafeControlAction | None,
) -> dict:
    """Return only evidence needed for one concise refinement."""
    payload = {
        "scenario": {
            "id": str(scenario.id),
            "description": str(scenario.scenario_description or ""),
            "category": str(scenario.scenario_category or ""),
            "hazard": str(scenario.related_hazard_description or ""),
            "losses": list(scenario.related_loss_descriptions or []),
        },
        "uca": None,
    }
    if source_uca is not None:
        payload["uca"] = {
            "id": str(source_uca.id),
            "type": str(getattr(source_uca.uca_type, "value", source_uca.uca_type)),
            "controller": str(source_uca.source_controller_name or ""),
            "action": str(source_uca.control_action_name or ""),
            "context": str(source_uca.refined_context or source_uca.context_hint or ""),
            "description": str(source_uca.refined_description or source_uca.description or ""),
        }
    return payload


def find_source_uca(
    scenario: LossScenario,
    ucas: list[UnsafeControlAction],
) -> UnsafeControlAction | None:
    """
    Finds the UCA associated with a loss scenario.
    """

    for uca in ucas:
        if str(uca.id) == str(
            scenario.source_uca_id
        ):
            return uca

    return None


def normalize_string_list(
    value
) -> list:
    """
    Normalizes an LLM value into a list of non-empty strings.
    """

    if value is None:
        return []

    if isinstance(value, str):
        text = value.strip()

        return [
            text
        ] if text else []

    if isinstance(value, list):
        return [
            str(item).strip()
            for item in value
            if str(item).strip()
        ]

    return [
        str(value).strip()
    ]


def unwrap_scenario_refinement(
    result: dict,
    scenario_id: str,
) -> dict:
    """
    Supports direct and wrapped-list responses.
    """

    wrapped_items = result.get(
        "refined_scenarios"
    )

    if not isinstance(
        wrapped_items,
        list,
    ):
        return result

    matching_item = next(
        (
            item
            for item in wrapped_items
            if isinstance(item, dict)
            and str(
                item.get("id", "")
            ) == str(scenario_id)
        ),
        None,
    )

    if matching_item:
        return matching_item

    if (
        len(wrapped_items) == 1
        and isinstance(
            wrapped_items[0],
            dict,
        )
    ):
        return wrapped_items[0]

    return result


def refine_loss_scenarios_with_llm(
    system_description: str,
    scenarios: list[LossScenario],
    ucas: list[UnsafeControlAction],
    max_scenarios: int = 30,
) -> list:
    """
    Refines a limited number of loss scenarios.

    Scenarios are not removed or filtered.
    """

    number_to_refine = min(
        len(scenarios),
        max_scenarios,
    )

    selected_scenarios = scenarios[
        :number_to_refine
    ]

    refined_count = 0

    print(
        "\nStarting LLM loss-scenario refinement..."
    )

    # print(
    #     f"Scenarios received: {len(scenarios)}"
    # )

    # print(
    #     f"Maximum scenarios to refine: "
    #     f"{max_scenarios}"
    # )

    for index, scenario in enumerate(
        selected_scenarios,
        start=1,
    ):
        # print(
        #     f"Refining loss scenario "
        #     f"{index}/{number_to_refine}: "
        #     f"{scenario.id}"
        # )

        source_uca = find_source_uca(
            scenario,
            ucas,
        )

        request_data = compact_scenario_payload(
            scenario,
            source_uca,
        )

        try:
            result = ask_llm_for_json(
                system_prompt=(
                    LOSS_SCENARIO_REFINEMENT_PROMPT
                    + COMPACT_OUTPUT_RULES
                ),
                user_content=json.dumps(
                    request_data,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
                debug_label=(
                    "Loss scenario refinement "
                    f"{scenario.id}"
                ),
            )

            refinement_data = (
                unwrap_scenario_refinement(
                    result=result,
                    scenario_id=scenario.id,
                )
            )

            refined_description = (
                refinement_data.get(
                    "refined_scenario_description"
                )
                or refinement_data.get(
                    "scenario_description"
                )
                or refinement_data.get(
                    "refined_description"
                )
                or ""
            )

            refined_causes = (
                refinement_data.get(
                    "refined_possible_causes"
                )
                or refinement_data.get(
                    "possible_causes"
                )
                or []
            )

            refined_mitigations = (
                refinement_data.get(
                    "refined_suggested_mitigations"
                )
                or refinement_data.get(
                    "suggested_mitigations"
                )
                or refinement_data.get(
                    "mitigations"
                )
                or []
            )

            refinement_rationale = (
                refinement_data.get(
                    "refinement_rationale"
                )
                or refinement_data.get(
                    "rationale"
                )
                or refinement_data.get(
                    "reasoning"
                )
                or ""
            )

            refined_description = str(
                refined_description
            ).strip()

            refined_causes = normalize_string_list(
                refined_causes
            )[:3]

            refined_mitigations = (
                normalize_string_list(
                    refined_mitigations
                )[:3]
            )

            refinement_rationale = str(
                refinement_rationale
            ).strip()

            if not refined_description:
                print(
                    f"{scenario.id}: no refined "
                    "scenario description was returned."
                )

                print(
                    json.dumps(
                        result,
                        indent=2,
                    )
                )

                continue

            scenario.refined_scenario_description = (
                refined_description
            )

            scenario.refined_possible_causes = (
                refined_causes
            )

            scenario.refined_suggested_mitigations = (
                refined_mitigations
            )

            scenario.refinement_rationale = (
                refinement_rationale
            )

            refined_count += 1

            # print(
            #     f"{scenario.id} refined successfully."
            # )

            # print(
            #     f"Original: "
            #     f"{scenario.scenario_description}"
            # )

            # print(
            #     f"Refined: "
            #     f"{scenario.refined_scenario_description}"
            # )

        except Exception as error:
            print(
                f"Loss scenario refinement failed "
                f"for {scenario.id}: "
                f"{type(error).__name__}: {error}"
            )

    print(
        "LLM loss-scenario refinement completed."
    )

    print(
        f"Loss scenarios successfully refined: "
        f"{refined_count}/{number_to_refine}"
    )

    return scenarios