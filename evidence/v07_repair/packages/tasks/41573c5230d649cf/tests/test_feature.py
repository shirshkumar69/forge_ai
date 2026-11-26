import click
import pytest
from click.testing import CliRunner

def run(data, **kw):
    @click.command()
    def cli(): click.echo(str(click.confirm("Proceed", **kw)))
    return CliRunner().invoke(cli,input=data)

@pytest.mark.parametrize("data,expected", [(" SI \n",True),("nein\n",False),("yes\nsi\n",True)])
def test_custom(data,expected):
    result=run(data,yes_tokens=[" Si "],no_tokens=["Nein"])
    assert result.exit_code==0 and result.output.rstrip().endswith(str(expected))
    assert "si/NEIN" in result.output
    if data.startswith("yes"): assert "invalid input" in result.output

def test_default_and_abort():
    assert run("\n",default=True,yes_tokens=["ok"]).output.rstrip().endswith("True")
    assert run("no\n",abort=True,yes_tokens=["ok"]).exit_code==1

@pytest.mark.parametrize("yes,no", [(["no"],None),([],None),([" "],None),([3],None),("ok",None),(["x"],[" X "])])
def test_invalid(yes,no):
    with pytest.raises(ValueError): click.confirm("Proceed",yes_tokens=yes,no_tokens=no)


def test_repair_affirmative_hint():
    result = run("\n", default=True, yes_tokens=[" Okay "], no_tokens=["nope"])
    assert result.exit_code == 0
    assert "OKAY/nope" in result.output
    assert result.output.rstrip().endswith("True")
