from normalize import normalize


def test_structurally_identical_prompts_share_a_template():
    a = normalize("Summarize order ORD-8842 placed on 2026-08-01 for $42.50")
    b = normalize("Summarize order ORD-1099 placed on 2026-08-03 for $15.00")
    assert a == b
    assert "<ID>" in a and "<TS>" in a and "<NUM>" in a


def test_masks_email_uuid_and_hex():
    t = normalize("send to jane.doe@example.com id 550e8400-e29b-41d4-a716-446655440000 sha deadbeefcafebabe1234")
    assert "<EMAIL>" in t
    assert "<UUID>" in t
    assert "<HEX>" in t
    assert "example.com" not in t


def test_different_structure_gives_different_template():
    assert normalize("What is the capital of France?") != normalize(
        "Summarize order ORD-1 placed on 2026-01-01 for $1.00"
    )
