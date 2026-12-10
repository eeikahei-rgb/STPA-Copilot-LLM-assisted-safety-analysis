from app.schemas.stpa import (
    ControlStructure,
    Controller,
    ControlledProcess,
    Subsystem,
)
from app.services import staged_extraction_service


def test_extract_subsystems_resolves_and_filters_members(monkeypatch):
    monkeypatch.setattr(
        staged_extraction_service,
        "ask_llm_for_json",
        lambda **kwargs: {
            "subsystems": [
                {
                    "id": "SUB-1",
                    "name": "Power subsystem",
                    "controller_ids": ["C-2", "BMS", "C-404"],
                    "controlled_process_ids": ["P-1", "Battery"],
                },
                {
                    "id": "SUB-2",
                    "name": "Unknown boundary",
                    "controller_ids": ["C-404"],
                    "controlled_process_ids": [],
                },
            ]
        },
    )
    controllers = [
        Controller(id="C-2", name="Microgrid controller"),
        Controller(id="C-3", name="BMS"),
    ]
    processes = [
        ControlledProcess(id="P-1", name="Battery"),
    ]

    subsystems = staged_extraction_service.extract_subsystems(
        "The source labels the power subsystem boundary.",
        controllers,
        processes,
    )

    assert subsystems == [
        Subsystem(
            id="SUB-1",
            name="Power subsystem",
            controller_ids=["C-2", "C-3"],
            controlled_process_ids=["P-1"],
        )
    ]

    structure = ControlStructure(
        controllers=controllers,
        controlled_processes=processes,
        subsystems=subsystems,
    )
    assert structure.subsystems[0].controller_ids == ["C-2", "C-3"]