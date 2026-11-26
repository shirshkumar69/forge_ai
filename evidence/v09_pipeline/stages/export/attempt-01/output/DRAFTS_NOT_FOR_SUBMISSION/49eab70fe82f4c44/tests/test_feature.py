from datetime import datetime, timezone, timedelta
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
