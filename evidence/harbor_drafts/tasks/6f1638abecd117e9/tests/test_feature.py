import click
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
    assert result.exit_code==code and result.output=="output\n"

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
