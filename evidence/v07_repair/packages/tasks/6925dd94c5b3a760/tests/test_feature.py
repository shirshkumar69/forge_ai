import click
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
