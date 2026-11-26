"""Test role: public-API behavior tests derived from contracts, not patches."""
TESTS = {
'completion_limit': '''import click
import pytest
from click.shell_completion import BashComplete, CompletionItem

@click.command()
@click.argument("value", shell_complete=lambda ctx, param, incomplete: [CompletionItem(v, help=v.upper()) for v in ("a", "b", "c")])
def cli(value): pass

def make(limit): return BashComplete(cli, {}, "cli", "_CLI_COMPLETE", completion_limit=limit)

@pytest.mark.parametrize("limit,values", [(None,["a","b","c"]),(0,[]),(1,["a"]),(8,["a","b","c"])])
def test_limits(limit,values):
    items=make(limit).get_completions([], "")
    assert [x.value for x in items]==values
    assert [x.help for x in items]==[v.upper() for v in values]

@pytest.mark.parametrize("limit", [-1, True, 1.5, "2"])
def test_invalid(limit):
    with pytest.raises(ValueError): make(limit)

def test_complete(monkeypatch):
    comp=make(1)
    monkeypatch.setattr(comp,"get_completion_args",lambda:([],""))
    assert comp.complete().splitlines()==["plain,a"]
''',
'expected_exit_codes': '''import click
import pytest
from click.testing import CliRunner

@click.command()
@click.argument("code",type=int)
def cli(code):
    click.echo("output")
    raise SystemExit(code)

@pytest.mark.parametrize("code,allowed", [(0,[0]),(3,[1,3]),(2,(i for i in [2,4])),(5,None)])
def test_accept(code,allowed):
    result=CliRunner().invoke(cli,[str(code)],expected_exit_codes=allowed)
    assert result.exit_code==code and result.output=="output\\n"

def test_reject():
    import sys
    stdout=sys.stdout
    with pytest.raises(AssertionError) as exc:
        CliRunner().invoke(cli,["7"],expected_exit_codes=[3,1])
    assert "7" in str(exc.value) and "[1, 3]" in str(exc.value)
    assert sys.stdout is stdout

@pytest.mark.parametrize("allowed", [[],[True],["0"]])
def test_invalid(allowed):
    with pytest.raises(ValueError): CliRunner().invoke(cli,["0"],expected_exit_codes=allowed)
''',
'yes_tokens': '''import click
import pytest
from click.testing import CliRunner

def run(data, **kw):
    @click.command()
    def cli(): click.echo(str(click.confirm("Proceed", **kw)))
    return CliRunner().invoke(cli,input=data)

@pytest.mark.parametrize("data,expected", [(" SI \\n",True),("nein\\n",False),("yes\\nsi\\n",True)])
def test_custom(data,expected):
    result=run(data,yes_tokens=[" Si "],no_tokens=["Nein"])
    assert result.exit_code==0 and result.output.rstrip().endswith(str(expected))
    assert "si/NEIN" in result.output
    if data.startswith("yes"): assert "invalid input" in result.output

def test_default_and_abort():
    assert run("\\n",default=True,yes_tokens=["ok"]).output.rstrip().endswith("True")
    assert run("no\\n",abort=True,yes_tokens=["ok"]).exit_code==1

@pytest.mark.parametrize("yes,no", [(["no"],None),([],None),([" "],None),([3],None),("ok",None),(["x"],[" X "])])
def test_invalid(yes,no):
    with pytest.raises(ValueError): click.confirm("Proceed",yes_tokens=yes,no_tokens=no)
''',
'timezone_policy': '''from datetime import datetime, timezone, timedelta
import click
import pytest

@pytest.mark.parametrize("value", ["2025-03-01",datetime(2025,3,1)])
def test_utc(value):
    assert click.DateTime(timezone_policy="utc").convert(value,None,None)==datetime(2025,3,1,tzinfo=timezone.utc)

@pytest.mark.parametrize("policy", ["preserve","utc","reject_naive"])
def test_aware(policy):
    aware=datetime(2025,3,1,tzinfo=timezone(timedelta(hours=5)))
    assert click.DateTime(timezone_policy=policy).convert(aware,None,None) is aware
    parsed=click.DateTime(["%Y-%m-%d%z"],timezone_policy=policy).convert("2025-03-01+0530",None,None)
    assert parsed.utcoffset()==timedelta(hours=5,minutes=30)

def test_reject_and_preserve():
    assert click.DateTime(timezone_policy="preserve").convert("2025-03-01",None,None).tzinfo is None
    with pytest.raises(click.BadParameter): click.DateTime(timezone_policy="reject_naive").convert("2025-03-01",None,None)
    with pytest.raises(click.BadParameter): click.DateTime(timezone_policy="utc").convert("bad",None,None)

def test_invalid():
    with pytest.raises(ValueError): click.DateTime(timezone_policy="local")
''',
'command_aliases': '''import click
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
        assert result.exit_code==0 and result.output=="deploy:site\\n"
    assert group.list_commands(click.Context(group))==["deploy"]

def test_normalized():
    group=make({"d":"deploy"},context_settings={"token_normalize_func":str.lower})
    result=CliRunner().invoke(group,["D","site"])
    assert result.exit_code==0 and result.output=="deploy:site\\n"

@pytest.mark.parametrize("aliases", [{"deploy":"deploy"},{"d":"missing"},{"d":"x","x":"deploy"},{"":"deploy"}])
def test_invalid(aliases):
    with pytest.raises(ValueError): make(aliases)

def test_registration_and_copy():
    aliases={"d":"deploy"}
    group=make(aliases)
    aliases.clear()
    assert group.get_command(click.Context(group),"d") is deploy
    with pytest.raises(ValueError): group.add_command(deploy,"d")
''',
}

def engineer(spec):
    return TESTS[spec['identifier']]
