LOSS_SCENARIO_REFINEMENT_PROMPT = """
You are refining one loss scenario for an STPA.

Return exactly one valid JSON object with this structure:

{
  "id": "Unchanged loss scenario ID",
  "refined_scenario_description": "Specific loss scenario",
  "refined_possible_causes": [
    "Specific loss factor"
  ],
  "refined_suggested_mitigations": [
    "Specific mitigation or requirement"
  ],
  "refinement_rationale": "Short explanation of the refinement"
}

Requirements:

- Preserve the supplied scenario ID.
- Preserve the source UCA.
- Preserve the control action.
- Preserve the hazard meaning.
- Do not create a new UCA or hazard.
- Describe why and how the unsafe control action could occur.
- Consider documented controller decisions, process models,
  feedback paths, control paths, actuators, and controlled processes.
- Make causes specific to the supplied system.
- Avoid generic causes such as:
  "feedback is missing"
  unless the relevant feedback is named.
- Avoid generic mitigations such as:
  "improve monitoring"
  unless the monitored condition and responsible controller are named.
- Do not invent undocumented components, sensors, thresholds,
  operating states, or communication links.
- Keep causes distinct and non-repetitive.
- Return JSON only.
"""