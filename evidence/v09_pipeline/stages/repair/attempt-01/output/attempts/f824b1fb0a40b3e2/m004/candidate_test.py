def test_repair_no_aliases():
    group = make(None)
    assert group.list_commands(click.Context(group)) == ["deploy"]
    assert group.get_command(click.Context(group), "unknown") is None
    result = CliRunner().invoke(group, ["deploy", "site"])
    assert result.exit_code == 0 and result.output == "deploy:site\n"
