from app.schemas.stpa import UCAType, UnsafeControlAction
from app.services.uca_similarity_service import reject_similar_ucas


def make_uca(uca_id, uca_type, description, context="", subtype=None, action="CA-6"):
    return UnsafeControlAction(
        id=uca_id,
        control_action_id=action,
        control_action_name="Hold",
        uca_type=uca_type,
        description=description,
        context_hint=context,
        duration_subtype=subtype,
    )


EXISTING = [
    make_uca(
        "UCA-1", UCAType.PROVIDED,
        "The Auto-Hold Module provides the Hold command while the vehicle is in the Vehicle Moving state.",
        "Vehicle Moving",
    ),
    make_uca(
        "UCA-2", UCAType.APPLIED_TOO_LONG,
        "The Auto-Hold Module provides the Hold command for longer than required, "
        "continuing after the driver initiates movement via acceleration.",
        "Driver initiates acceleration", "applied_too_long",
    ),
]


def test_rejects_rephrased_duplicate_of_existing_uca():
    candidate = make_uca(
        "NEW-1", UCAType.APPLIED_TOO_LONG,
        "The Auto-Hold Module continues providing the Hold command after the driver "
        "initiates movement by accelerating.",
        "Driver initiates acceleration", "applied_too_long",
    )

    kept, rejected = reject_similar_ucas([candidate], EXISTING)

    assert kept == []
    assert rejected == [candidate]


def test_keeps_opposing_state_and_different_type():
    disabled = make_uca(
        "NEW-2", UCAType.PROVIDED,
        "The Auto-Hold Module provides the Hold command while in the AH Disabled state.",
        "AH disabled",
    )
    enabled = make_uca(
        "NEW-3", UCAType.PROVIDED,
        "The Auto-Hold Module provides the Hold command while in the AH Enabled state.",
        "AH enabled",
    )
    stationary = make_uca(
        "NEW-4", UCAType.PROVIDED,
        "The Auto-Hold Module provides the Hold command while the vehicle is in the Vehicle Stationary state.",
        "Vehicle Stationary",
    )
    not_provided = make_uca(
        "NEW-5", UCAType.NOT_PROVIDED,
        "The Auto-Hold Module does not provide the Hold command while the vehicle is in the Vehicle Moving state.",
        "Vehicle Moving",
    )

    kept, rejected = reject_similar_ucas(
        [disabled, enabled, stationary, not_provided], EXISTING
    )

    assert kept == [disabled, enabled, stationary, not_provided]
    assert rejected == []


def test_rejects_similar_candidates_within_the_same_batch():
    first = make_uca(
        "NEW-6", UCAType.PROVIDED,
        "The Auto-Hold Module provides the Hold command while in the AH Disabled state.",
        "AH disabled",
    )
    second = make_uca(
        "NEW-7", UCAType.PROVIDED,
        "The Auto-Hold Module provides the Hold command when the AH Disabled state is active.",
        "AH disabled",
    )

    kept, rejected = reject_similar_ucas([first, second], EXISTING)

    assert kept == [first]
    assert rejected == [second]


def test_ignores_ucas_for_other_control_actions():
    other_action = make_uca(
        "NEW-8", UCAType.PROVIDED, EXISTING[0].description, "Vehicle Moving",
        action="CA-7",
    )

    kept, rejected = reject_similar_ucas([other_action], EXISTING)

    assert kept == [other_action]
    assert rejected == []
