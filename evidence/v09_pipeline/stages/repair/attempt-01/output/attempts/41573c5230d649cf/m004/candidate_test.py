def test_repair_affirmative_hint():
    result = run("\n", default=True, yes_tokens=[" Okay "], no_tokens=["nope"])
    assert result.exit_code == 0
    assert "OKAY/nope" in result.output
    assert result.output.rstrip().endswith("True")
