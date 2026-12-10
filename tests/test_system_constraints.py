from app.schemas.stpa import Hazard
from app.services import staged_extraction_service


def test_extract_system_constraints_skips_llm_without_hazards(monkeypatch):
    def fail_if_called(**kwargs):
        raise AssertionError("LLM should not run when there are no hazards")

    monkeypatch.setattr(
        staged_extraction_service,
        "ask_llm_for_json",
        fail_if_called,
    )

    assert staged_extraction_service.extract_system_constraints("system", []) == []


def test_extract_system_constraints_filters_and_normalizes_hazard_links(monkeypatch):
    monkeypatch.setattr(
        staged_extraction_service,
        "ask_llm_for_json",
        lambda **kwargs: {
            "system_constraints": [
                {
                    "id": "wrong-id",
                    "description": "The vehicle must remain stationary when holding is required.",
                    "related_hazards": ["H-1", "H-404", "H-1"],
                },
                {
                    "id": "also-wrong",
                    "description": "Untraceable constraint.",
                    "related_hazards": ["H-404"],
                },
                {
                    "id": "wrong-id-2",
                    "description": "The vehicle must remain safely controllable during operation.",
                    "related_hazards": ["H-2"],
                },
            ]
        },
    )
    hazards = [
        Hazard(id="H-1", description="Vehicle moves while holding is required."),
        Hazard(id="H-2", description="Vehicle loses directional control."),
    ]

    constraints = staged_extraction_service.extract_system_constraints(
        "system description",
        hazards,
    )

    assert [constraint.id for constraint in constraints] == ["SSC-1", "SSC-2"]
    assert [constraint.related_hazards for constraint in constraints] == [
        ["H-1"],
        ["H-2"],
    ]
