# -*- coding: utf-8 -*-
"""Pydantic schemas for the STPA application."""

from enum import Enum
from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


# ---------------------------------------------------------
# Shared review fields
# ---------------------------------------------------------

class Reviewable(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    review_status: str = "Pending"
    review_comment: str | None = None
    reviewed_by: str | None = None


# ---------------------------------------------------------
# STPA control structure
# ---------------------------------------------------------

class MissionPhase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    description: str | None = None

class Controller(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    description: str | None = None
    logic: str | None = None


class ControlledProcess(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    source_controller_id: list[str] = Field(default_factory=list)
    description: str | None = None


class ControlActionTargetType(str, Enum):
    CONTROLLER = "controller"
    CONTROLLED_PROCESS = "controlled_process"


class ControlAction(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    source_controller: str
    target_type: ControlActionTargetType
    target_id: str
    description: str | None = None

    # Enhanced & temporary compatibility fields
    target_component: str | None = None
    target_process: str | None = None
    target_controller: str | None = None

    @model_validator(mode="after")
    def populate_legacy_targets(self) -> "ControlAction":
        if self.target_type == ControlActionTargetType.CONTROLLED_PROCESS:
            self.target_process = self.target_id
            self.target_controller = None
            if not self.target_component:
                self.target_component = self.target_id
        elif self.target_type == ControlActionTargetType.CONTROLLER:
            self.target_controller = self.target_id
            self.target_process = None
            if not self.target_component:
                self.target_component = self.target_id
        return self


class FeedbackSourceType(str, Enum):
    CONTROLLED_PROCESS = "controlled_process"
    CONTROLLER = "controller"
    OPERATOR = "operator"
    SENSOR = "sensor"
    ENVIRONMENT = "environment"
    EXTERNAL_SYSTEM = "external_system"


class Feedback(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    source_type: FeedbackSourceType = FeedbackSourceType.CONTROLLED_PROCESS
    source_id: str = Field(
        validation_alias=AliasChoices("source_id", "source_process")
    )
    target_controller: str
    description: str | None = None


class Subsystem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    description: str | None = None
    controller_ids: list[str] = Field(default_factory=list)
    controlled_process_ids: list[str] = Field(default_factory=list)


class ControlStructure(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    mission_phases: list[MissionPhase] = Field(default_factory=list)
    controllers: list[Controller] = Field(default_factory=list)
    controlled_processes: list[ControlledProcess] = Field(default_factory=list)
    control_actions: list[ControlAction] = Field(default_factory=list)
    feedback: list[Feedback] = Field(default_factory=list)
    subsystems: list[Subsystem] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> "ControlStructure":
        controller_ids = {str(c.id) for c in self.controllers}
        process_ids = {str(p.id) for p in self.controlled_processes}
        phase_ids = {str(p.id) for p in self.mission_phases}

        for subsystem in self.subsystems:
            unknown_ids = (
                set(subsystem.controller_ids) - controller_ids
            ) | (
                set(subsystem.controlled_process_ids) - process_ids
            )
            if unknown_ids:
                raise ValueError(
                    f"Subsystem {subsystem.id} references unknown entities: "
                    f"{', '.join(sorted(unknown_ids))}."
                )

        for action in self.control_actions:
            source_controller_id = str(action.source_controller)
            if source_controller_id not in controller_ids:
                raise ValueError(
                    f"Control action {action.id} references unknown source controller "
                    f"{action.source_controller}."
                )

            target_type = (
                action.target_type.value
                if hasattr(action.target_type, "value")
                else str(action.target_type)
            ).strip().lower()

            target_id = str(action.target_id)

            if target_type == "controlled_process":
                if target_id not in process_ids:
                    raise ValueError(
                        f"Control action {action.id} references unknown controlled process "
                        f"{action.target_id}."
                    )
            elif target_type == "controller":
                if target_id not in controller_ids:
                    raise ValueError(
                        f"Control action {action.id} references unknown target controller "
                        f"{action.target_id}."
                    )
            else:
                raise ValueError(
                    f"Control action {action.id} has unsupported target type "
                    f"'{action.target_type}'."
                )

        for fb in self.feedback:
            target_controller_id = str(fb.target_controller)
            if target_controller_id not in controller_ids:
                raise ValueError(
                    f"Feedback {fb.id} references unknown target controller "
                    f"{fb.target_controller}."
                )

            source_type = (
                fb.source_type.value
                if hasattr(fb.source_type, "value")
                else str(fb.source_type)
            ).strip().lower()

            source_id = str(fb.source_id)

            if source_type == "controlled_process" and source_id not in process_ids:
                raise ValueError(
                    f"Feedback {fb.id} references unknown source process {fb.source_id}."
                )

            if source_type == "controller" and source_id not in controller_ids:
                raise ValueError(
                    f"Feedback {fb.id} references unknown source controller {fb.source_id}."
                )

        return self


# ---------------------------------------------------------
# Losses and hazards
# ---------------------------------------------------------

class Loss(Reviewable):
    id: str
    name: str | None = None
    description: str


class Hazard(Reviewable):
    id: str
    name: str | None = None
    description: str
    affected_component: str | None = None
    related_losses: list[str] = Field(default_factory=list)


class CandidateValidationStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class RefinementStatus(str, Enum):
    PROVISIONAL = "provisional"
    SELECTED = "selected"
    REFINED = "refined"
    UNSUPPORTED = "unsupported"
    REJECTED = "rejected"
    FAILED = "failed"


class HazardDirection(str, Enum):
    TOWARD_HAZARD = "toward_hazard"
    AWAY_FROM_HAZARD = "away_from_hazard"
    UNCLEAR = "unclear"


# ---------------------------------------------------------
# Unsafe Control Actions
# ---------------------------------------------------------

class UCAType(str, Enum):
    NOT_PROVIDED = "Not Provided"
    PROVIDED = "Provided"
    WRONG_TIMING = "Wrong Timing or Order"
    APPLIED_TOO_LONG = "Applied Too Long or Stopped Too Soon"


class DurationSubtype(str, Enum):
    APPLIED_TOO_LONG = "applied_too_long"
    STOPPED_TOO_SOON = "stopped_too_soon"


class HazardReference(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str | None = None
    description: str


class UnsafeControlAction(Reviewable):
    id: str

    control_action_id: str
    control_action_name: str

    source_controller_id: str | None = None
    source_controller_name: str | None = None

    target_type: ControlActionTargetType | None = None
    target_id: str | None = None
    target_name: str | None = None

    target_process_id: str | None = None
    target_process_name: str | None = None

    uca_type: UCAType

    mission_phase_id: str | None = None
    mission_phase_name: str | None = None

    related_hazards: list[HazardReference] = Field(default_factory=list)

    related_hazard_id: str | None = None
    related_hazard_description: str | None = None

    description: str

    context_hint: str | None = None
    candidate_context_key: str | None = None
    context_key: str | None = None

    unsafe_relationship: str | None = None
    timing_reference: str | None = None
    termination_condition: str | None = None

    duration_subtype: DurationSubtype | None = None

    relevance_score: float = 0.0
    priority: str = "Medium"
    filter_reason: str | None = None

    candidate_validation_status: CandidateValidationStatus = (
        CandidateValidationStatus.PENDING
    )
    candidate_valid: bool | None = None

    refinement_supported: bool | None = None
    phase_compatible: bool | None = None
    unsafe_relationship_supported: bool | None = None
    hazard_direction: HazardDirection | None = None
    refinement_issue_code: str | None = None
    refined_context: str | None = None

    refined_description: str | None = None
    refinement_rationale: str | None = None

    llm_reasoning: str | None = None
    llm_severity: int | None = None
    llm_likelihood: int | None = None

    refinement_status: RefinementStatus = RefinementStatus.PROVISIONAL
    refinement_error: str | None = None

    @model_validator(mode="after")
    def normalize_refinement_state(self) -> "UnsafeControlAction":
        has_refinement = bool(
            str(self.refined_context or "").strip()
            and str(self.refined_description or "").strip()
        )

        explicitly_unsupported = (
            self.refinement_supported is False
            or self.phase_compatible is False
            or self.unsafe_relationship_supported is False
            or self.hazard_direction in {
                HazardDirection.AWAY_FROM_HAZARD,
                HazardDirection.UNCLEAR,
            }
        )
        if explicitly_unsupported:
            self.refinement_status = RefinementStatus.UNSUPPORTED
            self.refinement_supported = False
            self.refinement_issue_code = (
                self.refinement_issue_code or "UNSUPPORTED_REFINEMENT"
            )
            self.refined_context = None
            self.refined_description = None
            self.context_key = None
            self.refinement_error = None
            return self

        if self.refinement_status == RefinementStatus.REFINED:
            causal_output_present = (
                self.unsafe_relationship_supported is True
                and self.hazard_direction == HazardDirection.TOWARD_HAZARD
            )
            legacy_causal_output = (
                self.unsafe_relationship_supported is None
                and self.hazard_direction is None
            )
            if not has_refinement:
                self.refinement_status = RefinementStatus.PROVISIONAL
                self.refinement_error = (
                    self.refinement_error
                    or "Refined status had no validated context and description."
                )
            elif not causal_output_present and not legacy_causal_output:
                self.refinement_status = RefinementStatus.UNSUPPORTED
                self.refinement_supported = False
                self.refinement_issue_code = (
                    self.refinement_issue_code or "UNSUPPORTED_REFINEMENT"
                )
                self.refined_context = None
                self.refined_description = None
                self.context_key = None
                self.refinement_error = None

        return self


# ---------------------------------------------------------
# Safety constraints
# ---------------------------------------------------------

class SafetyConstraint(Reviewable):
    id: str

    source_uca_id: str
    source_uca_description: str

    control_action_id: str
    control_action_name: str

    mission_phase_id: str | None = None
    mission_phase_name: str | None = None

    related_hazard_id: str | None = None
    related_hazard_description: str | None = None

    constraint_text: str
    rationale: str | None = None

    refined_constraint_text: str | None = None
    refined_rationale: str | None = None

    priority: str = "Medium"


class SystemConstraint(Reviewable):
    id: str
    description: str
    related_hazards: list[str] = Field(default_factory=list)


# ---------------------------------------------------------
# Loss scenarios
# ---------------------------------------------------------

class LossScenario(Reviewable):
    id: str

    source_uca_id: str
    source_uca_description: str

    control_action_id: str
    control_action_name: str

    mission_phase_id: str | None = None
    mission_phase_name: str | None = None

    related_hazard_id: str | None = None
    related_hazard_description: str | None = None

    related_loss_ids: list[str] = Field(default_factory=list)
    related_loss_descriptions: list[str] = Field(default_factory=list)

    scenario_category: str
    scenario_description: str

    possible_causes: list[str] = Field(default_factory=list)
    suggested_mitigations: list[str] = Field(default_factory=list)

    refined_scenario_description: str | None = None
    refined_possible_causes: list[str] | None = None
    refined_suggested_mitigations: list[str] | None = None
    refinement_rationale: str | None = None

    priority: str = "Medium"


# ---------------------------------------------------------
# Project and complete report
# ---------------------------------------------------------

class STPAProject(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    system_description: str

    losses: list[Loss] = Field(default_factory=list)
    hazards: list[Hazard] = Field(default_factory=list)


class STPASummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    total_mission_phases: int = 0
    total_controllers: int = 0
    total_controlled_processes: int = 0
    total_control_actions: int = 0
    total_feedback_paths: int = 0

    total_validation_issues: int = 0

    total_uca_candidates: int = 0
    total_ucas: int = 0
    accepted_ucas: int = 0
    rejected_uca_candidates: int = 0
    pending_uca_candidates: int = 0
    refined_ucas: int = 0
    provisional_ucas: int = 0
    failed_uca_refinements: int = 0
    unsupported_uca_refinements: int = 0
    attempted_uca_refinements: int = 0
    refinement_limit: int = 0
    refinement_complete: bool = False
    critical_priority_ucas: int = 0
    high_priority_ucas: int = 0
    medium_priority_ucas: int = 0
    low_priority_ucas: int = 0

    total_safety_constraints: int = 0
    total_system_constraints: int = 0
    total_loss_scenarios: int = 0

    minimum_priority: str = "Medium"


class FullSTPAReport(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    project_id: str
    project_name: str
    system_description: str

    losses: list[Loss] = Field(default_factory=list)
    hazards: list[Hazard] = Field(default_factory=list)

    control_structure: ControlStructure

    validation_issues: list[str] = Field(default_factory=list)

    unsafe_control_actions: list[UnsafeControlAction] = Field(default_factory=list)
    unsupported_uca_candidates: list[UnsafeControlAction] = Field(default_factory=list)
    failed_uca_candidates: list[UnsafeControlAction] = Field(default_factory=list)
    unattempted_uca_candidates: list[UnsafeControlAction] = Field(default_factory=list)

    rejected_uca_candidates: list[UnsafeControlAction] = Field(default_factory=list)
    rejected_unsafe_control_actions: list[UnsafeControlAction] = Field(default_factory=list)

    safety_constraints: list[SafetyConstraint] = Field(default_factory=list)
    system_constraints: list[SystemConstraint] = Field(default_factory=list)
    loss_scenarios: list[LossScenario] = Field(default_factory=list)

    summary: STPASummary


# ---------------------------------------------------------
# Quality assessment
# ---------------------------------------------------------

class QualityIssue(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    severity: str
    category: str
    description: str
    recommendation: str


class QualityAssessment(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    quality_score: float
    review_required: bool

    issues: list[QualityIssue] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


# ---------------------------------------------------------
# API request models
# ---------------------------------------------------------

class EvaluationRequest(BaseModel):
    dataset_file: str


class ReviewItemRequest(BaseModel):
    report_id: str
    item_id: str
    status: str

    reviewer: str | None = None
    comment: str | None = None