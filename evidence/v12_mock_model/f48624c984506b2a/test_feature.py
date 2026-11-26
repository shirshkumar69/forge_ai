from click.globals import resolve_color_default

def test_fallback():
    assert resolve_color_default(fallback_color=True) is True

def test_override():
    assert resolve_color_default(False, fallback_color=True) is False

def test_default():
    assert resolve_color_default(fallback_color=None) is None
