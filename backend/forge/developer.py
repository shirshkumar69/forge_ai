"""Developer role: guarded source transformations on supported Click surfaces."""
import ast
import difflib

class Edits:
    def __init__(self, text): self.text=text
    def replace(self, old, new):
        if self.text.count(old)!=1: raise ValueError('Expected exactly one source anchor: '+repr(old[:90]))
        self.text=self.text.replace(old,new,1)
    def method(self, owner, name, edits):
        tree=ast.parse(self.text)
        scope=tree.body if not owner else next(n.body for n in tree.body if isinstance(n,ast.ClassDef) and n.name==owner)
        node=next(n for n in scope if isinstance(n,ast.FunctionDef) and n.name==name and not any(ast.unparse(d).endswith('overload') for d in n.decorator_list))
        lines=self.text.splitlines(keepends=True); start=node.lineno-1; end=node.end_lineno
        block=Edits(''.join(lines[start:end]))
        for old,new in edits: block.replace(old,new)
        self.text=''.join(lines[:start])+block.text+''.join(lines[end:])

def develop(spec, original):
    e=Edits(original); ident=spec['identifier']
    if ident=='completion_limit':
        e.method('ShellComplete','__init__',[( '        complete_var: str,\n','        complete_var: str,\n        *,\n        completion_limit: int | None = None,\n'),('        self.cli = cli','        if completion_limit is not None and (\n            type(completion_limit) is not int or completion_limit < 0\n        ):\n            raise ValueError("completion_limit must be a non-negative integer or None")\n        self.completion_limit = completion_limit\n        self.cli = cli')])
        e.method('ShellComplete','get_completions',[('        return obj.shell_complete(ctx, incomplete)','        items = obj.shell_complete(ctx, incomplete)\n        return items if self.completion_limit is None else items[:self.completion_limit]')])
    elif ident=='expected_exit_codes':
        e.method('CliRunner','invoke', [('        **extra: t.Any,','        *,\n        expected_exit_codes: cabc.Iterable[int] | None = None,\n        **extra: t.Any,'),('        exc_info = None','        allowed = None if expected_exit_codes is None else tuple(expected_exit_codes)\n        if allowed is not None and (not allowed or any(type(code) is not int for code in allowed)):\n            raise ValueError("expected_exit_codes must contain integers")\n        exc_info = None'),('        return Result(','        if allowed is not None and exit_code not in allowed:\n            raise AssertionError(f"Exit code {exit_code} not in {sorted(set(allowed))}")\n\n        return Result(')])
    elif ident=='yes_tokens':
        e.method('','confirm', [('    err: bool = False,','    err: bool = False,\n    *,\n    yes_tokens: cabc.Iterable[str] | None = None,\n    no_tokens: cabc.Iterable[str] | None = None,'),('    prompt = _build_prompt(','    def normalize(tokens, fallback):\n        if tokens is None:\n            return fallback\n        if isinstance(tokens, str):\n            raise ValueError("Confirmation vocabulary must be an iterable of tokens")\n        tokens = tuple(tokens)\n        if not tokens or any(not isinstance(v, str) or not v.strip() for v in tokens):\n            raise ValueError("Confirmation tokens must be nonempty strings")\n        return tuple(v.strip().lower() for v in tokens)\n\n    yes = normalize(yes_tokens, ("y", "yes"))\n    no = normalize(no_tokens, ("n", "no"))\n    if set(yes) & set(no):\n        raise ValueError("Confirmation vocabularies overlap")\n    yes_hint = yes[0].upper() if default is True else yes[0]\n    no_hint = no[0].upper() if default is False else no[0]\n    prompt = _build_prompt('),('        "y/n" if default is None else ("Y/n" if default else "y/N"),','        f"{yes_hint}/{no_hint}",'),('if value in ("y", "yes"):','if value in yes:'),('elif value in ("n", "no"):','elif value in no:')])
    elif ident=='timezone_policy':
        e.replace('from datetime import datetime\n','from datetime import datetime\nfrom datetime import timezone\n')
        e.method('DateTime','__init__',[('def __init__(self, formats: cabc.Sequence[str] | None = None):','def __init__(self, formats: cabc.Sequence[str] | None = None, *, timezone_policy: str = "preserve"):\n        if timezone_policy not in ("preserve", "utc", "reject_naive"):\n            raise ValueError("Unknown timezone_policy")\n        self.timezone_policy = timezone_policy')])
        e.method('DateTime','convert',[('        if isinstance(value, datetime):\n            return value','        def apply_policy(parsed: datetime) -> datetime:\n            if self.timezone_policy == "preserve" or parsed.utcoffset() is not None:\n                return parsed\n            if self.timezone_policy == "utc":\n                return parsed.replace(tzinfo=timezone.utc)\n            self.fail("Timezone information is required.", param, ctx)\n\n        if isinstance(value, datetime):\n            return apply_policy(value)'),('                return converted','                return apply_policy(converted)')])
    elif ident=='command_aliases':
        e.method('Group','__init__',[('        **kwargs: t.Any,','        *,\n        command_aliases: cabc.Mapping[str, str] | None = None,\n        **kwargs: t.Any,'),('        self.commands = commands','        self.commands = commands\n        self.command_aliases = dict(command_aliases or {})\n        for alias, target in self.command_aliases.items():\n            if (not isinstance(alias, str) or not alias or alias in commands\n                or not isinstance(target, str) or target not in commands):\n                raise ValueError(f"Invalid command alias: {alias!r}")')])
        e.method('Group','add_command',[('        _check_nested_chain(self, name, cmd, register=True)','        if name in self.command_aliases:\n            raise ValueError(f"Command name conflicts with alias: {name!r}")\n        _check_nested_chain(self, name, cmd, register=True)')])
        e.method('Group','get_command',[('        return self.commands.get(cmd_name)','        return self.commands.get(self.command_aliases.get(cmd_name, cmd_name))')])
        e.method('Group','resolve_command',[('        return cmd_name if cmd else None, cmd, args[1:]','        if cmd is not None:\n            cmd_name = self.command_aliases.get(cmd_name, cmd_name)\n        return cmd_name if cmd else None, cmd, args[1:]')])
    else: raise ValueError('Unsupported feature operator')
    ast.parse(e.text)
    return e.text

def patch(path, original, updated):
    if original==updated: raise ValueError('Empty patch')
    return ''.join(difflib.unified_diff(original.splitlines(keepends=True),updated.splitlines(keepends=True),fromfile='a/'+path,tofile='b/'+path))
