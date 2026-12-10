# -*- coding: utf-8 -*-
"""Section prompts for grounded STPA source extraction from PDF content."""

PDF_GROUNDING_RULES = """
You are a professional systems engineer preparing source material for an STPA.
Use only facts supported by the supplied PDF text or page images, including
diagrams, labels, tables, legends, and arrow directions. Preserve source
terminology and abbreviations where practical. Label any requested hypothetical
examples and record uncertainty in assumptions. Return one valid JSON object
with only the requested keys; do not use Markdown, comments, or explanatory
text outside it.
"""

PDF_BRIEF_EXPLANATION_PROMPT = PDF_GROUNDING_RULES + """

Write a system description.

accepted_context contains the already extracted controllers, controlled_processes,
feedback, system_states and control_actions. Use it as the authoritative list of
entities and use the PDF text and page images for purpose, objectives, goals,
larger-system context and scenarios. Refer to the accepted entities by their exact
names; do not introduce controllers, processes, feedback, states or control
actions that are missing from accepted_context.

Cover in description:  
1. the system's main purpose 
2. with bullet points systems primary objectives
3. with bullet points high-level goals
4. the main controllers, their decisions and control actions
5. the controlled processes/actuated behavior each controller affects
6. key feedback or sensed information used to make decisions
7. relevant persistent states or modes and what changes between them.
8. if the system under study is not highest level system, describe the larger system it operates within.
9. include highest level system main states
10. Invent scenarios or usecases where system can be used.

Do not list every item exhaustively like a table; write connected, descriptive prose that explains relationships
and behavior, not just names.

Return exactly:
{
  "system_name": "Documented system name",
  "brief_explanation": "System description",
  "assumptions": ["Ambiguity or conflict"]
}
"""

PDF_CONTROLLERS_PROMPT = PDF_GROUNDING_RULES + """

Extract controllers from given input.

DEFINITION
In STPA, a Controller is a decision-making entity within a control loop. It must possess the ability to:
1. Receive Information (Feedback or Constraints).
2. Process that information based on a mental model or algorithm.
3. Issue a command (Control Action) to influence a Controlled Process or another Controller.

A Controller can be a Human, Software, or Hardware. It is defined by its function, not just its physical 
presence.

TASK
Analyze the provided text or graph to identify all functional control loops. For every loop 
identified, extract the Controller and its associated components.

EXTRACTION STEPS
1. Scan for Entities: Identify all components, people, and software modules mentioned.
2. Identify Interactions: Determine which entities send "commands," "instructions," "signals," or 
"actions" to others.
3. Verify the Loop: For an entity to be a Controller, it MUST have:
   - An Output (Control Action) sent to a Controlled Process or another Controller.
   - An Input (Feedback/Information) received from that Process or Controller.
4. Determine Hierarchy: Note if a Controller in one loop acts as the "Controlled Process" in a 
higher-level loop, such an entity is still only a Controller; its role as a control target is expressed
later through control actions whose target_type is "controller". 
5. Please carefully trace the arrows in the image. An arrow pointing FROM A TO B implies A is the Controller and B is the Process/Receiver.
Consider arrows in all directions.

Return exactly:
{
  "controllers": [
    {
      "id": "C-1",
      "name": "Controller name",
      "responsibility": "Documented control responsibility",
      "evidence": "Detailed concise supporting reference"
    }
  ],
  "assumptions": ["Ambiguous controller role"]
}
"""

PDF_CONTROLLED_PROCESSES_PROMPT = PDF_GROUNDING_RULES + """

TASK
Analyze the provided text or graph to identify all controlled processes. For every process 
identified, map it to the controller that manages it and the feedback it generates.

DUPLICATE RULE
accepted_context.controllers lists the entities already accepted as controllers.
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
Controller) and the information it sends back (the Feedback).
4. Skip any entity that is already an accepted controller.
5. Please carefully trace the arrows in the image. An arrow pointing FROM A TO B implies A is the Controller and B is the Process/Receiver.
6. A controlled process may receive commands from multiple controllers. If so write all source_controller_id values to list.

Return exactly:
{
  "controlled_processes": [
    {
      "id": "P-1",
      "name": "Controlled process name",
      "source_controller_id": ["Accepted C-* controller IDs"],
      "description": "Behavior being controlled",
      "evidence": "Detailed concise supporting reference"
    }
  ],
  "assumptions": ["Ambiguous process role"]
}
"""

PDF_SYSTEM_STATES_PROMPT = PDF_GROUNDING_RULES + """

You are extracting safety-relevant operational modes, mission phases, system states
and transitions for an STPA control structure.

Rules:
- Extract system states at both levels, higher and lower hierarchy: 
  - analyse the system hierarchy to determine higher and lower level states
  - include both higher and lower level states in the extraction
- Include persistent modes such as enabled, disabled, manual, automatic,
  standby, degraded, or emergency when supported.
- Include safety-relevant transitions such as startup, shutdown, or
  transition to motion when supported.
- For vehicle-related systems, distinguish stationary from moving operation
  when it changes the safety or applicability of control actions. Keep these
  phases separate from component modes such as enabled or disabled.
- Enabled and disabled states may be separate modes when they change
  control authority or allowed actions.
- permitted_actions and prohibited_actions are JSON lists with one documented
  control action name per entry (never one comma-separated string). Use []
  when the source does not state them.
- Include system state changes at higher hierarchy levels, such as the whole vehicle being stationary or moving, when relevant.



Return exactly:
{
  "system_states": [
    {
      "name": "Persistent state name",
      "description": "What distinguishes the state",
      "controller_authority": "Documented authority or null",
      "permitted_actions": ["Documented action name"],
      "prohibited_actions": ["Documented action name"],
      "entry_condition": "Documented condition or null",
      "exit_condition": "Documented condition or null",
      "evidence": "Short supporting reference"
    }
  ],
  "assumptions": ["Ambiguous state or transition"]
}
"""

PDF_FEEDBACK_PROMPT = PDF_GROUNDING_RULES + """

Extract one directed feedback or information edge per documented source-target
pair using the supplied accepted controller and controlled-process lists.
Feedback references must match the staged STPA schema exactly:
- target_controller is always an accepted C-* controller ID, never P-*.
- source_type=controller requires an accepted C-* source_id.
- source_type=controlled_process requires an accepted P-* source_id.
- A measurement whose producer is not an accepted structural entity uses
  source_type=sensor and a concise signal or sensor name as source_id.
- Never use a broad source such as Vehicle unless Vehicle is an accepted entity.
- A controller-to-process arrow is a control action, not feedback.

Raw sensor data supplied to automation is not automatically feedback to a
human. Create sensor-to-human feedback only when a display, indication,
warning, gauge, status, or direct presentation is documented. Intentional human
input is a control action, not feedback to the same human. Do not infer feedback
merely because a controller would benefit from it. Combine duplicate edges.

Rules:
- Treat feedbacks in graphs or images always as separate, do not merge them into a single action.


Return exactly:
{
  "feedback": [
    {
      "id": "F-1",
      "name": "Feedback or information name",
      "source_type": "controlled_process or controller or operator or sensor or environment or external_system",
      "source_id": "Accepted C-* or P-* ID" or sensor,
      "target_controller": "Accepted C-* controller ID",
      "purpose": "Documented use or null",
      "observable_form": "feedback sensor signal or display or status or physical observation or message or unknown",
      "evidence": "Short supporting reference"
    }
  ],
  "assumptions": ["Ambiguous information path"]
}
"""

PDF_CONTROL_ACTIONS_PROMPT = PDF_GROUNDING_RULES + """
Extract directed control actions using the supplied accepted controller and
controlled-process lists, accepted system states, and accepted context. 
A control action is an observable command, request, setpoint, authorization, mode selection, or intentional operator input.
Preserve source and target direction. 

RULES:
- Separate opposing action, like enable/disable, increase/decrease, or start/stop into distinct control actions.
- Do not merge multiple control actions into one. Look for separators like commas, semicolons, or conjunctions indicating distinct actions.
- Do not emit measurements, states, observations, or physical effects as actions.

APPLICABLE-STATE RULES
- applicable_states is always a JSON list of complete written statements.
- Use accepted_context.system_states as the authoritative state list.
- Every statement must name the state and explain the action's authority,
  applicability, intended effect, and relevant preconditions in readable prose.
- Good: "AH enabled: The Auto-hold module may issue Hold when vehicle speed is
  zero and the brake pedal is released because automatic holding is active."
- Bad: "MP-2", "AH enabled", "enabled", or "speed_zero".
- If no state relationship is supported, return []. Do not invent one.
- required_when, prohibited_when, and permitted_or_harmless_when are also lists
  of complete written statements.
- Do not place the same condition in contradictory polarity lists.

INTENDED EFFECT RULES
- intended_effect is always a complete written statement describing the action and why it is needed.

PROHIBITED-WHEN RULES
- prohibited_when is always a list of complete written statements describing conditions or states in which the control action would be unsafe.

PERMITTED-OR-HARMLESS-WHEN RULES
- permitted_or_harmless_when is always a list of complete written statements describing conditions or states in which the control action is permitted or harmless.

TARGET TYPE AND TARGET ID RULES
- A target_type of "controller" must use a C-* target ID.
- A target_type of "controlled_process" must use a P-* target ID.
- A controller commanding another accepted controller uses target_type "controller" and that C-* ID.
- source_controller must always use a C-* ID.
- A controlled process must not be used as a control-action source.
- reject any control action that violates the target type and target ID rules.
- Treat control actions in graphs or images always as separate, do not merge them into a single action.

Return exactly:
{
  "control_actions": [
    {
      "id": "CA-1",
      "name": "Control action name",
      "source_controller": "Accepted C-* controller IDs",
      "target_type": "controller or controlled_process",
      "target_id": "C-* or P-* target ID",
      "intended_effect": "Two complete sentences describing the action and why it is needed",
      "applicable_states": ["State name: complete written explanation of how and why the action applies in this state"],
      "required_when": ["Complete written condition when control action is required"],
      "prohibited_when": ["Complete written condition in which state control action would be unsafe"],
      "permitted_or_harmless_when": ["Complete written condition in which state control action is permitted or harmless"],
      "evidence": "Short supporting reference"
    }
  ],
  "assumptions": ["Ambiguous action or rule"]
}
"""

# Compatibility name. New code should call each section prompt separately.
PDF_SYSTEM_EXTRACTION_PROMPT = PDF_BRIEF_EXPLANATION_PROMPT
SYSTEM_EXTRACTION_PROMPT = PDF_SYSTEM_EXTRACTION_PROMPT
