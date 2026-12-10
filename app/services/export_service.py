# -*- coding: utf-8 -*-
"""
Created on Tue May 12 16:40:09 2026

@author: eeikahei
"""

import json
import os
from datetime import datetime
from pathlib import Path

from app.schemas.stpa import FullSTPAReport


EXPORT_DIR = Path("exports")


def ensure_export_dir():
    EXPORT_DIR.mkdir(exist_ok=True)


def safe_filename(text: str) -> str:
    """
    Creates a filesystem-safe filename.
    """

    return (
        text.lower()
        .replace(" ", "_")
        .replace("/", "_")
        .replace("\\", "_")
        .replace(":", "_")
    )


def _without_null_fields(value):
    if isinstance(value, dict):
        return {
            key: _without_null_fields(item)
            for key, item in value.items()
            if item is not None
        }
    if isinstance(value, list):
        return [
            _without_null_fields(item)
            for item in value
            if item is not None
        ]
    return value

def export_report_to_json(
    report: FullSTPAReport
) -> str:
    """
    Exports the full STPA report to a JSON file.
    """

    ensure_export_dir()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    filename = (
        f"{safe_filename(report.project_id)}_"
        f"{timestamp}_stpa_report.json"
    )

    file_path = EXPORT_DIR / filename

    if hasattr(report, "model_dump"):
        data = report.model_dump()
    else:
        data = report.dict()

    data = _without_null_fields(data)
    data.pop("safety_constraints", None)
    if isinstance(data.get("summary"), dict):
        data["summary"].pop("total_safety_constraints", None)

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False
        )

    return str(file_path)


def export_report_to_markdown(
    report: FullSTPAReport
) -> str:
    """
    Exports the full STPA report to a Markdown file.
    """

    ensure_export_dir()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    filename = (
        f"{safe_filename(report.project_id)}_"
        f"{timestamp}_stpa_report.md"
    )

    file_path = EXPORT_DIR / filename

    lines = []

    lines.append(f"# STPA Report: {report.project_name}")
    lines.append("")
    lines.append(f"**Project ID:** {report.project_id}")
    lines.append("")
    lines.append("## System Description")
    lines.append("")
    lines.append(report.system_description)
    lines.append("")

    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Mission phases: {report.summary.total_mission_phases}")
    lines.append(f"- Controllers: {report.summary.total_controllers}")
    lines.append(f"- Controlled processes: {report.summary.total_controlled_processes}")
    lines.append(f"- Control actions: {report.summary.total_control_actions}")
    lines.append(f"- Feedback paths: {report.summary.total_feedback_paths}")
    lines.append(f"- Validation issues: {report.summary.total_validation_issues}")
    lines.append(f"- UCA candidates: {report.summary.total_uca_candidates}")
    lines.append(f"- Final Unsafe Control Actions: {report.summary.total_ucas}")
    lines.append(
        f"- Rejected UCA candidates: "
        f"{report.summary.rejected_uca_candidates}"
    )
    lines.append(f"- Refined UCAs: {report.summary.refined_ucas}")
    lines.append(f"- Unattempted UCA hypotheses: {report.summary.provisional_ucas}")
    lines.append(f"- Failed UCA refinements: {report.summary.failed_uca_refinements}")
    unsupported_count = getattr(
        report.summary, "unsupported_uca_refinements", 0
    )
    attempted_count = getattr(
        report.summary, "attempted_uca_refinements", 0
    )
    lines.append(f"- Unsupported UCA refinements: {unsupported_count}")
    lines.append(f"- Attempted UCA refinements: {attempted_count}")
    lines.append(f"- UCA refinement limit: {report.summary.refinement_limit}")
    lines.append(
        f"- UCA refinement complete: "
        f"{'Yes' if report.summary.refinement_complete else 'No'}"
    )
    lines.append(f"- Critical-priority UCAs: {report.summary.critical_priority_ucas}")
    lines.append(f"- High-priority UCAs: {report.summary.high_priority_ucas}")
    lines.append(f"- Medium-priority UCAs: {report.summary.medium_priority_ucas}")
    lines.append(f"- Low-priority UCAs: {report.summary.low_priority_ucas}")
    lines.append(f"- System safety constraints: {report.summary.total_system_constraints}")
    lines.append(f"- Loss scenarios: {report.summary.total_loss_scenarios}")
    lines.append("")

    lines.append("## Losses")
    lines.append("")
    for loss in report.losses:
        lines.append(f"- **{loss.id}:** {loss.description}")
    lines.append("")

    lines.append("## Hazards")
    lines.append("")
    for hazard in report.hazards:
        related = ", ".join(hazard.related_losses)
        lines.append(f"- **{hazard.id}:** {hazard.description}")
        lines.append(f"  - Related losses: {related}")
    lines.append("")

    lines.append("## System Safety Constraints")
    lines.append("")
    for constraint in report.system_constraints:
        lines.append(f"- **{constraint.id}:** {constraint.description}")
        lines.append(
            f"  - Related hazards: {', '.join(constraint.related_hazards)}"
        )
    if not report.system_constraints:
        lines.append("- No system safety constraints were derived.")
    lines.append("")

    lines.append("## Control Structure")
    lines.append("")

    lines.append("### Mission Phases")
    lines.append("")
    for phase in report.control_structure.mission_phases:
        lines.append(f"- **{phase.id}: {phase.name}** — {phase.description}")
    lines.append("")

    lines.append("### Controllers")
    lines.append("")
    for controller in report.control_structure.controllers:
        lines.append(f"- **{controller.id}: {controller.name}** — {controller.description}")
    lines.append("")

    lines.append("### Controlled Processes")
    lines.append("")
    for process in report.control_structure.controlled_processes:
        lines.append(f"- **{process.id}: {process.name}: {', '.join(process.source_controller_id)}** — {process.description}")
    lines.append("")

    lines.append("### Control Actions")
    lines.append("")
    for action in report.control_structure.control_actions:
        target_type = (
            action.target_type.value
            if hasattr(action.target_type, "value")
            else str(action.target_type)
        )
        lines.append(
            f"- **{action.id}: {action.name}** "
            f"({action.source_controller} → {target_type}:{action.target_id}) — "
            f"{action.description or ''}"
        )
    lines.append("")

    lines.append("### Feedback")
    lines.append("")
    for feedback in report.control_structure.feedback:
        source_type = (
            feedback.source_type.value
            if hasattr(feedback.source_type, "value")
            else str(feedback.source_type)
        )
        lines.append(
            f"- **{feedback.id}: {feedback.name}** "
            f"({source_type}:{feedback.source_id} → {feedback.target_controller}) — "
            f"{feedback.description or ''}"
        )
    lines.append("")

    lines.append("## Validation Issues")
    lines.append("")
    if report.validation_issues:
        for issue in report.validation_issues:
            lines.append(f"- {issue}")
    else:
        lines.append("- No validation issues reported.")
    lines.append("")

    refined_ucas = report.unsafe_control_actions
    unsupported_ucas = report.unsupported_uca_candidates
    failed_ucas = report.failed_uca_candidates
    unattempted_ucas = report.unattempted_uca_candidates
    lines.append("## Unsafe Control Actions")
    lines.append("")
    for uca in refined_ucas:
        lines.append(f"### {uca.id}: {uca.control_action_name}")
        lines.append("")
        lines.append(f"- **Type:** {uca.uca_type}")
        refinement_status = (
            uca.refinement_status.value
            if hasattr(uca.refinement_status, "value")
            else str(uca.refinement_status)
        )
        lines.append(f"- **Refinement status:** {refinement_status}")
        if uca.refinement_error:
            lines.append(f"- **Refinement error:** {uca.refinement_error}")
        lines.append(
            f"- **Mission phase:** "
            f"{uca.mission_phase_name or 'No specific mode or phase'}"
        )
        related_hazards = getattr(uca, "related_hazards", None) or []
        if related_hazards:
            related = ", ".join(str(item.id) for item in related_hazards)
        else:
            related = uca.related_hazard_id or "Not specified"
        lines.append(f"- **Related hazards:** {related}")
        lines.append(f"- **Priority:** {uca.priority}")
        lines.append(f"- **Relevance score:** {uca.relevance_score}")
        
        lines.append(f"- **Original description:** {uca.description}")

        if uca.refined_description:
            lines.append(f"- **Refined description:** {uca.refined_description}")

        if uca.refinement_rationale:
            lines.append(f"- **Refinement rationale:** {uca.refinement_rationale}")

        lines.append(f"- **Reason:** {uca.filter_reason}")

        lines.append("")

    lines.append("## Unsupported UCA Hypotheses")
    lines.append("")
    if unsupported_ucas:
        for uca in unsupported_ucas:
            lines.append(f"- **{uca.id}: {uca.control_action_name}**")
            lines.append(
                f"  - Reason: {uca.refinement_rationale or 'Not specified'}"
            )
    else:
        lines.append("- No UCA hypotheses were marked unsupported.")
    lines.append("")
    lines.append("## Failed UCA Refinement Attempts")
    lines.append("")
    if failed_ucas:
        for uca in failed_ucas:
            lines.append(f"- **{uca.id}: {uca.control_action_name}**")
            lines.append(f"  - Error: {uca.refinement_error or 'Not specified'}")
    else:
        lines.append("- No UCA refinement attempts failed.")
    lines.append("")
    lines.append("## Unattempted UCA Hypotheses")
    lines.append("")
    if unattempted_ucas:
        for uca in unattempted_ucas:
            lines.append(f"- **{uca.id}: {uca.control_action_name}**")
            lines.append(f"  - Original description: {uca.description}")
    else:
        lines.append("- No UCA hypotheses remain unattempted.")
    lines.append("")
    lines.append("## Rejected UCA Candidates")
    lines.append("")
    if report.rejected_uca_candidates:
        for uca in report.rejected_uca_candidates:
            lines.append(f"- **{uca.id}: {uca.control_action_name}**")
            lines.append(f"  - Type: {uca.uca_type}")
            lines.append(
                f"  - Validation issue: "
                f"{uca.validation_issue or 'Not specified'}"
            )
            lines.append(
                f"  - Validation confidence: "
                f"{uca.validation_confidence:.2f}"
            )
    else:
        lines.append("- No UCA candidates were rejected.")
    lines.append("")

    lines.append("## Loss Scenarios")
    lines.append("")
    for scenario in report.loss_scenarios:
        lines.append(f"### {scenario.id}")
        lines.append("")
        lines.append(f"- **Source UCA:** {scenario.source_uca_id}")
        lines.append(f"- **Category:** {scenario.scenario_category}")
        lines.append(f"- **Priority:** {scenario.priority}")
        lines.append(f"- **Description:** {scenario.scenario_description}")
        lines.append("")
        lines.append("**Possible causes:**")
        lines.append("")
        for cause in scenario.possible_causes:
            lines.append(f"- {cause}")
        lines.append("")
        lines.append("**Suggested mitigations:**")
        lines.append("")
        for mitigation in scenario.suggested_mitigations:
            lines.append(f"- {mitigation}")
        lines.append("")

    with open(file_path, "w", encoding="utf-8") as file:
        file.write("\n".join(lines))

    return str(file_path)