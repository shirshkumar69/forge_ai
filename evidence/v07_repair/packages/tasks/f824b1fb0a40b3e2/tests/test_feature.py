import click
import pytest
from click.testing import CliRunner

@click.command()
@click.argument("value")
@click.pass_context
def deploy(ctx,value): click.echo(f"{ctx.parent.invoked_subcommand}:{value}")

def make(aliases,**kw): return click.Group(commands={"deploy":deploy},command_aliases=aliases,**kw)

def test_dispatch():
    group=make({"d":"deploy"})
    assert group.get_command(click.Context(group),"d") is deploy
    for name in ("d","deploy"):
        result=CliRunner().invoke(group,[name,"site"])
        assert result.exit_code==0 and result.output=="deploy:site\n"
    assert group.list_commands(click.Context(group))==["deploy"]

def test_normalized():
    group=make({"d":"deploy"},context_settings={"token_normalize_func":str.lower})
    result=CliRunner().invoke(group,["D","site"])
    assert result.exit_code==0 and result.output=="deploy:site\n"

@pytest.mark.parametrize("aliases", [{"deploy":"deploy"},{"d":"missing"},{"d":"x","x":"deploy"},{"":"deploy"}])
def test_invalid(aliases):
    with pytest.raises(ValueError): make(aliases)

def test_registration_and_copy():
    aliases={"d":"deploy"}
    group=make(aliases)
    aliases.clear()
    assert group.get_command(click.Context(group),"d") is deploy
    with pytest.raises(ValueError): group.add_command(deploy,"d")


def test_repair_no_aliases():
    group = make(None)
    assert group.list_commands(click.Context(group)) == ["deploy"]
    assert group.get_command(click.Context(group), "unknown") is None
    result = CliRunner().invoke(group, ["deploy", "site"])
    assert result.exit_code == 0 and result.output == "deploy:site\n"
