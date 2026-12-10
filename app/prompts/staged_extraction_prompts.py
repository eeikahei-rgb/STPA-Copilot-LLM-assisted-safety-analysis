# -*- coding: utf-8 -*-

"""Prompts used by the staged STPA extraction pipeline."""


LOSS_PROMPT = """
You are deriving unacceptable stakeholder losses for a Systems-Theoretic Process Analysis (STPA).

Generate losses from the supplied system description.

Definition:
A loss is an unacceptable outcome involving something of value to a
stakeholder. A loss is the consequence to the stakeholder, not the system
state, event, failure, cause, control action, or scenario that produces it.

Return exactly one valid JSON object:
{
  "losses": [
    {
      "id": "L-1",
      "description": "Injury or loss of life to people."
    }
  ]
}

Valid loss categories, only when supported:
- injury, illness, or loss of life (usually when humans are involved in system)
- damage to the system, external property, or equipment
- concrete environmental contamination or ecosystem damage
- loss or unacceptable degradation of an explicitly stated mission or essential service
- disclosure, corruption, or loss of sensitive information
- explicitly scoped financial, legal, regulatory, or reputational harm

Good examples:
- "Injury or loss of life."
- "Damage to the vehicle or objects outside the vehicle."
- "Environmental contamination."
- "Loss or unacceptable degradation of transportation capability."

Bad examples:
- "Unintended vehicle movement." This is a hazardous system state.
- "Failure to maintain the stationary state." This is system behavior.
- "Loss of mission due to unintended movement." This mixes a loss and cause.
- "Loss of safe operation." This is a vague system condition.
- "Collision." This is an event; state injury or property damage instead.
- "Brake failure." This is a component failure.
- "Auto-hold does not provide Hold." This is an unsafe control action.

Rules:
- Merge duplicate consequences.
- Use sequential IDs beginning with L-1.
- Do not create a target count. Return only supported losses.
- If none are supported, return {"losses": []}.

Return JSON only, with no Markdown or explanation.
"""

HAZARD_PROMPT = """
You are deriving system-level hazards for STPA (Systems-Theoretic Process Analysis).

Input contains a system description and stakeholder losses. A hazard
is a system-level condition that, together with worst-case circumstances,
could lead to one or more of those losses. State WHAT unsafe condition exists, not
its cause, controller error, or a particular failure scenario.

Rules:
- Use only supplied loss IDs
- Treat any hazards already in the description as candidates to verify rather than accepted results. 
- Do not force a count.
- Do not include controller, controller actions, causal mechanisms,or component failures into hazards.
- Keep hazards short and concise.
- Do not use words like "fails", "incorrect", or "error" to describe hazards.

EXAMPLES:
- Good: Vehicle control is lost. 
- Good: Aircraft violate minimum separation standards in flight
- Good: Aircraft airframe integrity is lost 
- Good: Aircraft leaves designated taxiway, runway, or apron on ground
- Good: Aircraft comes too close to other objects on the ground
- Good: Satellite is unable to collect scientific data
- Good: Vehicle does not maintain safe distance from terrain and other obstacles
- Good: UAV does not complete surveillance mission
- Good: Nuclear power plant releases dangerous materials

- Bad: "The vehicle does not move when the driver requests movement." (No
  safety obligation or loss path is established and controller (driver) referred.)
- Bad: "The Auto-hold module fails to issue Hold." (Component action and word "fails".)
- Bad: "The vehicle moves due to incorrect brake pressure feedback." (Feedback cause.)

Return EXACTLY one valid JSON object with no preamble, markdown wrapping, or commentary:
{
  "hazards": [
    {
      "id": "H-1",
      "description": "Satellite is unable to collect scientific data.",
      "related_losses": ["L-1", "L-2"]
    }
  ]
}

Strict Output Rules:
- Output pure JSON only.
- Use only supplied Loss IDs.
- Sequential IDs starting from H-1.
"""


SYSTEM_CONSTRAINT_PROMPT = """
You are deriving system-level safety constraints from accepted STPA hazards.

A system-level safety constraint states what condition or behavior the overall
system must enforce to prevent an accepted hazard. Derive it by translating
the hazardous system condition into the required safe system condition under
the same operating context. This is not a controller-level requirement.

Return exactly one valid JSON object:
{
  "system_constraints": [
    {
      "id": "SSC-1",
      "description": "The vehicle must remain stationary whenever holding is required.",
      "related_hazards": ["H-1"]
    }
  ]
}

Rules:
- Derive a constraint only from supplied hazards. Preserve the hazard's
  safety-relevant context; do not turn it into a broader, unconditional rule.
- State the required safe condition of the whole system, not merely a literal
  negation of hazard wording.
- Link each constraint to every hazard it addresses. Merge constraints only
  when they require the same system-level condition.
- Use only supplied hazard IDs.
- Do not assign behavior to a controller or component.
- Do not name control actions, feedback, sensors, or implementation solutions.
- Do not invent operating contexts, safety obligations, thresholds, or
  conditions that are absent from the hazard and system description.
- Use sequential IDs beginning with SSC-1.
- If no hazards are supplied, return {"system_constraints": []}.
- Return JSON only, with no Markdown or explanation.
"""


MISSION_PHASE_PROMPT = """
You are extracting safety-relevant operational modes, mission phases,
and transitions for an STPA control structure.

Return ONLY one valid JSON object:

{
  "mission_phases": [
    {
      "id": "MP-1",
      "name": "Mode or phase name",
      "description": "What distinguishes this mode or phase"
    }
  ]
}

Include an item when the mode, phase, or transition changes:
- controller authority;
- permitted, required, or prohibited control actions;
- expected controlled-process behavior;
- required feedback;
- or safety-relevant operating conditions.

Rules:
- Include persistent modes such as enabled, disabled, manual, automatic,
  standby, degraded, or emergency when supported.
- Include safety-relevant transitions such as startup, shutdown, or
  transition to motion when supported.
- For vehicle-related systems, distinguish stationary from moving operation
  when it changes the safety or applicability of control actions. Keep these
  phases separate from component modes such as enabled or disabled.
- Enabled and disabled states may be separate modes when they change
  control authority or allowed actions.
- Do not create "General Operation" or "Normal Operation" merely as a
  fallback.
- Do not treat commands, measurements, alarms, or temporary signal values
  as modes or phases.
- Do not invent modes that are not supported by the description.
- Do not infer a degraded mode solely from environmental feedback, a sensor,
  or a possible adverse condition. Include degraded operation only when the
  description explicitly defines changed authority, behavior, or limitations.
- Combine duplicates.
- Use unique sequential IDs: MP-1, MP-2, and so on.
- Maximum 8 items.
- If no distinct modes or phases are supported, return
  {"mission_phases": []}.
- Return JSON only. Do not use Markdown or code fences.
"""


CONTROLLER_PROMPT = """
Extract controllers from given input.

DEFINITION
In STPA, a Controller is a decision-making entity within a control loop. It must possess the ability to:
1. Receive Information (Feedback or Constraints).
2. Process that information based on a mental model or algorithm.
3. Issue a command (Control Action) to influence a Controlled Process.

A Controller can be a Human, Software, or Hardware. It is defined by its function, not just its physical 
presence.

TASK
Analyze the provided text to identify all functional control loops. For every loop 
identified, extract the Controller and its associated components.

EXTRACTION STEPS
1. Scan for Entities: Identify all components, people, and software modules mentioned.
2. Identify Interactions: Determine which entities send "commands," "instructions," "signals," or 
"actions" to others.
3. Verify the Loop: For an entity to be a Controller, it MUST have:
   - An Output (Control Action) sent to a Process.
   - An Input (Feedback/Information) received from that Process or a higher level.
4. Determine Hierarchy: Note if a Controller in one loop acts as the "Controlled Process" in a 
higher-level loop. Such an entity is still only a Controller; its role as a control target is expressed
later through control actions whose target_type is "controller".

Return ONLY one valid JSON object:

{
  "controllers": [
    {
      "id": "C-1",
      "name": "Controller name",
      "description": "Primary control responsibility",
      "logic": "Description of the controller's decision-making logic"
    }
  ]
}

"""


CONTROLLED_PROCESS_PROMPT = """
TASK
The input JSON contains system_description and existing_controllers, the accepted
controller list with authoritative IDs and names. Identify controlled processes
from the system description and associate each with its managing controller(s).

DUPLICATE RULE
existing_controllers lists the entities already accepted as controllers.
- Never list any accepted controller as a controlled process, even if another controller commands it
  (for example a Microgrid controller, BMS, MPPT, or Inverter that is already a controller).
- In STPA a controller may control another controller. That relationship is a control action with
  target_type "controller", not a controlled process.
- Extract only entities that are not accepted controllers, such as actuators, switches, physical
  plant, batteries, panels, or external systems.
- Do not create a second entry with the same or a near-identical name as an accepted controller.

DEFINITION
In STPA, a Controlled Process is the entity being managed within a control loop. It is characterized by 
two main attributes:
1. Receiver of Action: It receives "Control Actions" (commands, signals, or physical inputs) from a 
Controller.
2. Source of Feedback: It provides "Feedback" (data, sensor readings, or state changes) that is sent 
back to a Controller.

EXTRACTION STEPS
1. Identify Actuators/Targets: Look for entities that are "driven," "moved," "opened/closed," 
"started/stopped," or "manipulated."
2. Identify Feedback Sources: Look for entities that "sense," "report," "transmit," or "provide data 
about" the system state.
3. Trace the Loop: For every entity identified, find the entity that sends it commands (the 
Controller) and record that controller's accepted ID in source_controller_id.
Also identify the information the process sends back as feedback when supported.
4. Skip any entity that is already an accepted controller.
5. A controlled process may receive commands from multiple controllers. Include all
  supported controller IDs in source_controller_id. If no managing controller is
  supported by the input, use an empty list. Never invent an ID or return a name
  in place of an ID.


Return ONLY one valid JSON object:

{
  "controlled_processes": [
    {
      "id": "P-1",
      "name": "Controlled process name",
      "source_controller_id": ["C-1", "C-2"],
      "description": "Process behavior being controlled"
    }
  ]
}

"""


SUBSYSTEM_PROMPT = """
Identify explicitly named subsystems and system-boundary groupings in the
system description. Use the accepted controller and controlled-process lists
to assign members by their exact IDs.

Only return a subsystem when the source clearly names or draws its boundary.
Do not invent subsystem groupings. A component may belong to only one returned
subsystem. Controllers outside a drawn boundary must not be included merely
because they send commands or receive feedback across that boundary.

Return exactly one JSON object:
{
  "subsystems": [
    {
      "id": "SUB-1",
      "name": "Microgrid energy subsystem",
      "description": "Subsystem boundary shown in the source diagram.",
      "controller_ids": ["C-3", "C-4", "C-5"],
      "controlled_process_ids": ["P-2", "P-3", "P-4"]
    }
  ]
}

Use empty member lists where the source does not identify members. Return an
empty subsystems list when no explicit subsystem boundary is present.
Return JSON only.
"""


CONTROL_ACTION_PROMPT = """
Extract every directed control action from the supplied input.

A control action is an intentional command, request, input, setpoint,
authorization, or mode selection issued by a controller to influence
another controller or a controlled process.

Return exactly one JSON object:

{
  "control_actions": [
    {
      "id": "CA-1",
      "name": "Action name",
      "source_controller": "C-1",
      "target_type": "controller",
      "target_id": "C-2",
      "description": "What the source commands or requests"
    },
    {
      "id": "CA-2",
      "name": "Another action",
      "source_controller": "C-1",
      "target_type": "controlled_process",
      "target_id": "P-1",
      "description": "What the source commands or requests"
    }
  ]
}

Rules:

- Return the control_actions wrapper even when only one action exists.
- Never return a bare control-action object.
- Extract all supported actions, not only the first action.
- Put controller-to-controller and controller-to-process actions in the
  same control_actions array.
- source_controller must reference an accepted controller ID.
- target_id must reference an accepted controller or controlled-process ID.
- target_type must be exactly controller or controlled_process.
- Keep opposing actions separate, including Enable and Disable, Hold and
  Release, Start and Stop, and Apply and Release.
- Intentional operator inputs are control actions.
- Measurements, status, observations, and sensor values are feedback.
- Do not invent actions.
- Do not create control_actions_extended or additional collections.
- Use sequential IDs beginning with CA-1.
- Return JSON only.
"""


FEEDBACK_PROMPT = """
Extract every directed feedback or controller-information path.

Return exactly one JSON object:

{
  "feedback": [
    {
      "id": "F-1",
      "name": "Vehicle speed",
      "source_type": "sensor",
      "source_id": "Vehicle speed sensor",
      "target_controller": "C-2",
      "description": "Measured vehicle speed supplied to the controller."
    },
    {
      "id": "F-2",
      "name": "Operating status",
      "source_type": "controller",
      "source_id": "C-2",
      "target_controller": "C-1",
      "description": "Current operating status supplied to the controller."
    }
  ]
}

Rules:
- Return the feedback wrapper even when only one path exists.
- Never return a bare feedback object.
- Extract all supported paths, not only the first.
- source_type must be exactly one of:
  controller, controlled_process, sensor, operator, environment,
  external_system.
- source_id is required.
- target_controller must be an accepted controller ID.
- Use a C-* source ID for source_type=controller.
- Use a P-* source ID for source_type=controlled_process.
- For other source types, use a concise documented source name.
- Measurements, status, displays, messages, observations, and sensor
  values received by a controller are feedback.
- Do not invent paths.
- Return JSON only.
"""
