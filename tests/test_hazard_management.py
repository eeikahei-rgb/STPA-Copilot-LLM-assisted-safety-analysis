import pytest

from app import main
from app.schemas.stpa import (
    ControlAction,
    ControlActionTargetType,
    ControlledProcess,
    ControlStructure,
    Controller,
    FullSTPAReport,
    Hazard,
    HazardReference,
    Loss,
    LossScenario,
    STPASummary,
    SystemConstraint,
    UCAType,
    UnsafeControlAction,
)


def make_report(**updates):
    report_data = {
        "project_id": "project-1",
        "project_name": "Test project",
        "system_description": "Test system",
        "control_structure": ControlStructure(),
        "summary": STPASummary(),
        "hazards": [
            Hazard(id="H-1", description="Hazard one"),
            Hazard(id="H-3", description="Hazard three"),
        ],
    }
    report_data.update(updates)
    return FullSTPAReport(**report_data)


def make_uca(uca_id, *, hazard_refs=None, legacy_hazard_id=None):
    return UnsafeControlAction(
        id=uca_id,
        control_action_id="CA-1",
        control_action_name="Stop",
        uca_type=UCAType.NOT_PROVIDED,
        description="Unsafe action",
        related_hazards=hazard_refs or [],
        related_hazard_id=legacy_hazard_id,
    )


def test_add_hazard_assigns_next_id_and_saves(monkeypatch):
    report = make_report(losses=[Loss(id="L-1", description="Loss one")])
    saved = {}
    monkeypatch.setattr(main, "load_report", lambda report_id: report.model_dump(mode="json"))
    monkeypatch.setattr(
        main,
        "update_report",
        lambda report_id, data: saved.update(data),
    )

    result = main.add_hazard(
        "report-1",
        main.HazardCreateRequest(
            name="  Thermal event  ",
            description="  Battery temperature exceeds limits.  ",
            affected_component=" Battery ",
            related_losses=["L-1"],
        ),
    )

    added = result["report"]["hazards"][-1]
    assert added["id"] == "H-4"
    assert added["name"] == "Thermal event"
    assert added["description"] == "Battery temperature exceeds limits."
    assert added["affected_component"] == "Battery"
    assert added["related_losses"] == ["L-1"]
    assert saved["hazards"][-1]["id"] == "H-4"


def test_delete_hazard_removes_linked_ucas_and_preserves_unrelated(monkeypatch):
    report = make_report(
        unsafe_control_actions=[
            make_uca(
                "UCA-1",
                hazard_refs=[HazardReference(id="H-1", description="Hazard one")],
            ),
            make_uca("UCA-2", legacy_hazard_id="H-1"),
            make_uca(
                "UCA-3",
                hazard_refs=[HazardReference(id="H-3", description="Hazard three")],
            ),
        ],
        unsupported_uca_candidates=[
            make_uca("UCA-4", legacy_hazard_id="H-1"),
        ],
    )
    saved = {}
    monkeypatch.setattr(main, "load_report", lambda report_id: report.model_dump(mode="json"))
    monkeypatch.setattr(
        main,
        "update_report",
        lambda report_id, data: saved.update(data),
    )

    result = main.delete_hazard("report-1", "H-1")
    updated = FullSTPAReport.model_validate(saved)

    assert result["deleted_uca_ids"] == ["UCA-1", "UCA-2", "UCA-4"]
    assert [hazard.id for hazard in updated.hazards] == ["H-3"]
    assert [uca.id for uca in updated.unsafe_control_actions] == ["UCA-3"]
    assert updated.unsupported_uca_candidates == []


def test_generate_more_control_action_ucas_preserves_existing_candidates(monkeypatch):
    action = ControlAction(
        id="CA-1",
        name="Hold",
        source_controller="C-1",
        target_type=ControlActionTargetType.CONTROLLED_PROCESS,
        target_id="P-1",
    )
    existing = UnsafeControlAction(
        id="UCA-1",
        control_action_id="CA-1",
        control_action_name="Hold",
        uca_type=UCAType.APPLIED_TOO_LONG,
        description="Hold continues after the driver requests acceleration.",
        context_hint="Driver requests acceleration",
        candidate_context_key="driver requests acceleration",
        termination_condition="driver requests acceleration",
        duration_subtype="applied_too_long",
    )
    duplicate = existing.model_copy(update={"id": "UCA-NEW"})
    newly_discovered = UnsafeControlAction(
        id="UCA-NEW-2",
        control_action_id="CA-1",
        control_action_name="Hold",
        uca_type=UCAType.PROVIDED,
        description="Hold is provided while auto-hold is disabled.",
        context_hint="Auto-hold is disabled",
        candidate_context_key="auto-hold is disabled",
    )
    report = make_report(
        control_structure=ControlStructure(
            controllers=[Controller(id="C-1", name="Auto-Hold")],
            controlled_processes=[
                ControlledProcess(
                    id="P-1",
                    name="Braking system",
                    source_controller_id=["C-1"],
                )
            ],
            control_actions=[action],
        ),
        unsafe_control_actions=[existing],
    )
    stored = {"report": report.model_dump(mode="json")}
    monkeypatch.setattr(main, "load_report", lambda report_id: stored["report"])
    monkeypatch.setattr(
        main,
        "update_report",
        lambda report_id, data: stored.update(report=data),
    )
    monkeypatch.setattr(
        main,
        "generate_unsafe_control_actions",
        lambda **kwargs: [duplicate, newly_discovered],
    )
    monkeypatch.setattr(
        main, "environment_flag", lambda name, default=False: False
    )

    result = main.generate_control_action_ucas(
        "report-1",
        "CA-1",
        {"regenerate": False},
    )
    updated = FullSTPAReport.model_validate(result["report"])

    assert [uca.uca_type for uca in updated.unsafe_control_actions] == [
        UCAType.APPLIED_TOO_LONG,
        UCAType.PROVIDED,
    ]
    assert result["candidate_count"] == 1


def test_replace_control_action_ucas_removes_old_ucas_and_derived_artifacts(monkeypatch):
    action = ControlAction(
        id="CA-1",
        name="Hold",
        source_controller="C-1",
        target_type=ControlActionTargetType.CONTROLLED_PROCESS,
        target_id="P-1",
    )
    old = make_uca("UCA-1")
    other = make_uca("UCA-2").model_copy(update={"control_action_id": "CA-2"})
    scenarios = [
        LossScenario(
            id=f"LS-{index}",
            source_uca_id=uca_id,
            source_uca_description="Unsafe action",
            control_action_id="CA-1",
            control_action_name="Hold",
            scenario_category="Process model",
            scenario_description="Derived scenario",
        )
        for index, uca_id in enumerate(("UCA-1", "UCA-2"), 1)
    ]
    fresh = UnsafeControlAction(
        id="UCA-NEW",
        control_action_id="CA-1",
        control_action_name="Hold",
        uca_type=UCAType.PROVIDED,
        description="Hold is provided while auto-hold is disabled.",
        context_hint="Auto-hold is disabled",
    )
    report = make_report(
        control_structure=ControlStructure(
            controllers=[Controller(id="C-1", name="Auto-Hold")],
            controlled_processes=[
                ControlledProcess(
                    id="P-1", name="Braking system", source_controller_id=["C-1"]
                )
            ],
            control_actions=[action],
        ),
        unsafe_control_actions=[old, other],
        loss_scenarios=scenarios,
    )
    stored = {"report": report.model_dump(mode="json")}
    monkeypatch.setattr(main, "load_report", lambda report_id: stored["report"])
    monkeypatch.setattr(
        main, "update_report", lambda report_id, data: stored.update(report=data)
    )
    # The old UCA would be a duplicate of this one if it were not removed first.
    monkeypatch.setattr(
        main, "generate_unsafe_control_actions", lambda **kwargs: [old, fresh]
    )
    monkeypatch.setattr(main, "environment_flag", lambda name, default=False: False)

    result = main.generate_control_action_ucas(
        "report-1", "CA-1", {"regenerate": True}
    )
    updated = FullSTPAReport.model_validate(result["report"])

    assert [uca.id for uca in updated.unsafe_control_actions] == [
        "UCA-2",
        "UCA-3",
        "UCA-4",
    ]
    assert [uca.control_action_id for uca in updated.unsafe_control_actions] == [
        "CA-2",
        "CA-1",
        "CA-1",
    ]
    assert [item.source_uca_id for item in updated.loss_scenarios] == ["UCA-2"]
    assert updated.summary.total_loss_scenarios == 1


def test_add_loss_assigns_next_id_and_saves(monkeypatch):
    report = make_report(losses=[Loss(id="L-1", description="Loss one")])
    saved = {}
    monkeypatch.setattr(main, "load_report", lambda report_id: report.model_dump(mode="json"))
    monkeypatch.setattr(
        main,
        "update_report",
        lambda report_id, data: saved.update(data),
    )

    result = main.add_loss(
        "report-1",
        main.LossCreateRequest(
            name="  Service loss  ",
            description="  Power delivery is unavailable.  ",
        ),
    )

    added = result["report"]["losses"][-1]
    assert added["id"] == "L-2"
    assert added["name"] == "Service loss"
    assert added["description"] == "Power delivery is unavailable."
    assert saved["losses"][-1]["id"] == "L-2"


def test_delete_loss_removes_only_orphaned_hazards(monkeypatch):
    report = make_report(
        losses=[
            Loss(id="L-1", description="Loss one"),
            Loss(id="L-2", description="Loss two"),
        ],
        hazards=[
            Hazard(id="H-1", description="Orphaned", related_losses=["L-1"]),
            Hazard(
                id="H-2",
                description="Still linked",
                related_losses=["L-1", "L-2"],
            ),
            Hazard(id="H-3", description="Unrelated", related_losses=[]),
        ],
        unsafe_control_actions=[
            make_uca(
                "UCA-1",
                hazard_refs=[HazardReference(id="H-1", description="Orphaned")],
            ),
        ],
        system_constraints=[
            SystemConstraint(
                id="SSC-1",
                description="Preserve live hazard references",
                related_hazards=["H-1", "H-2"],
            ),
        ],
        loss_scenarios=[
            LossScenario(
                id="LS-1",
                source_uca_id="UCA-1",
                source_uca_description="Unsafe action",
                control_action_id="CA-1",
                control_action_name="Stop",
                scenario_category="Process model",
                scenario_description="Only the deleted loss",
                related_loss_ids=["L-1"],
                related_loss_descriptions=["Loss one"],
            ),
            LossScenario(
                id="LS-2",
                source_uca_id="UCA-2",
                source_uca_description="Another unsafe action",
                control_action_id="CA-2",
                control_action_name="Continue",
                scenario_category="Process model",
                scenario_description="Two losses",
                related_loss_ids=["L-1", "L-2"],
                related_loss_descriptions=["Loss one", "Loss two"],
            ),
        ],
    )
    saved = {}
    monkeypatch.setattr(main, "load_report", lambda report_id: report.model_dump(mode="json"))
    monkeypatch.setattr(
        main,
        "update_report",
        lambda report_id, data: saved.update(data),
    )

    result = main.delete_loss("report-1", "L-1")
    updated = FullSTPAReport.model_validate(saved)

    assert result["deleted_hazard_ids"] == ["H-1"]
    assert result["deleted_uca_ids"] == ["UCA-1"]
    assert [loss.id for loss in updated.losses] == ["L-2"]
    assert [hazard.id for hazard in updated.hazards] == ["H-2", "H-3"]
    assert updated.hazards[0].related_losses == ["L-2"]
    assert updated.system_constraints[0].related_hazards == ["H-2"]
    assert [scenario.id for scenario in updated.loss_scenarios] == ["LS-2"]
    assert updated.loss_scenarios[0].related_loss_ids == ["L-2"]
    assert updated.loss_scenarios[0].related_loss_descriptions == ["Loss two"]


def test_generate_loss_scenarios_uses_all_unique_uca_collections(monkeypatch):
    report = make_report(
        unsafe_control_actions=[make_uca("UCA-1")],
        unsupported_uca_candidates=[make_uca("UCA-2")],
        failed_uca_candidates=[make_uca("UCA-3")],
        unattempted_uca_candidates=[make_uca("UCA-4")],
        rejected_uca_candidates=[make_uca("UCA-5")],
    )
    saved = {}
    observed = {}
    monkeypatch.setattr(main, "load_report", lambda report_id: report.model_dump(mode="json"))
    monkeypatch.setattr(
        main,
        "update_report",
        lambda report_id, data: saved.update(data),
    )

    def capture_generated_ucas(**kwargs):
        observed["ucas"] = kwargs["ucas"]
        observed["minimum_priority"] = kwargs["minimum_priority"]
        return []

    monkeypatch.setattr(main, "generate_loss_scenarios", capture_generated_ucas)

    main.generate_loss_scenarios_for_report(
        "report-1",
        main.LossScenarioGenerationRequest(regenerate=True),
    )

    assert [uca.id for uca in observed["ucas"]] == [
        "UCA-1",
        "UCA-2",
        "UCA-3",
        "UCA-4",
        "UCA-5",
    ]
    assert observed["minimum_priority"] == "Unclassified"


def test_generate_loss_scenarios_preserves_existing_scenarios(monkeypatch):
    report = make_report(
        unsafe_control_actions=[make_uca("UCA-1"), make_uca("UCA-2")],
        loss_scenarios=[
            LossScenario(
                id="LS-1",
                source_uca_id="UCA-1",
                source_uca_description="Existing scenario source",
                control_action_id="CA-1",
                control_action_name="Stop",
                scenario_category="Process model",
                scenario_description="Existing scenario",
            ),
        ],
    )
    saved = {}
    observed = {}
    monkeypatch.setattr(main, "load_report", lambda report_id: report.model_dump(mode="json"))
    monkeypatch.setattr(
        main,
        "update_report",
        lambda report_id, data: saved.update(data),
    )

    def capture_generated_ucas(**kwargs):
        observed["ucas"] = kwargs["ucas"]
        return []

    monkeypatch.setattr(main, "generate_loss_scenarios", capture_generated_ucas)

    main.generate_loss_scenarios_for_report(
        "report-1",
        main.LossScenarioGenerationRequest(),
    )

    assert [uca.id for uca in observed["ucas"]] == ["UCA-2"]
    assert [scenario["id"] for scenario in saved["loss_scenarios"]] == ["LS-1"]