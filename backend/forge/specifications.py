"""Architect role: explicit, reusable behavior contracts for supported feature operators."""
CONTRACTS = {
 'completion_limit': ('ShellComplete', 'src/click/shell_completion.py', [
 'Add keyword-only completion_limit: int | None = None to ShellComplete construction. None means unlimited. Reject negative integers, booleans and non-integers with ValueError.',
 'get_completions returns at most that many CompletionItem objects, in original order with their metadata intact. Zero returns an empty list. The ordinary complete() path also respects the limit.',
 'Do not change the default completion behavior or existing completion methods.']),
 'expected_exit_codes': ('CliRunner', 'src/click/testing.py', [
 'Add keyword-only expected_exit_codes: Iterable[int] | None = None to CliRunner.invoke. Consume an iterable once before invoking the command; reject an empty iterable, booleans and non-integer entries with ValueError.',
 'When specified, return the ordinary Result if its actual exit code is accepted. Otherwise raise AssertionError containing the actual code and the sorted allowed codes, after restoring isolated streams. Do not pass this argument to the command.',
 'None preserves existing result and exception behavior; catch_exceptions=False still propagates underlying exceptions.']),
 'yes_tokens': ('confirm', 'src/click/termui.py', [
 'Add keyword-only yes_tokens and no_tokens, each an iterable of strings or None. None retains the respective existing tokens (y, yes / n, no). Normalize tokens by strip and lower; reject strings as containers, empty sets, blank or non-string tokens, and overlap with ValueError before prompting.',
 'Recognize configured responses only, retry invalid input, and preserve default-on-empty, abort and err behavior. Display the first normalized affirmative and negative tokens in the default hint for custom vocabulary; uppercase the default token. When neither vocabulary is customized retain the original y/n display.',
 'Do not modify ordinary prompt behavior.']),
 'timezone_policy': ('DateTime', 'src/click/types.py', [
 'Add keyword-only timezone_policy with values preserve (default), utc, or reject_naive; reject any other value with ValueError at construction.',
 'Apply the policy both to parsed strings and datetime objects. Preserve keeps values as before; utc attaches UTC to naive values without changing wall time; reject_naive raises BadParameter for naive values. Values with a non-None utcoffset retain their existing timezone in every mode.',
 'Keep the configured formats, parsing order and invalid-format errors unchanged.']),
 'command_aliases': ('Group', 'src/click/core.py', [
 'Add keyword-only command_aliases: Mapping[str, str] | None = None to Group construction. Copy the mapping. Each nonempty alias must be distinct from real command names and target an already registered canonical command; reject invalid mappings and later registration under an alias with ValueError.',
 'Resolve aliases in get_command and normal CLI invocation, including existing token normalization. Use the canonical command name as the resolved name and in ctx.invoked_subcommand. Canonical and alias execution must preserve arguments.',
 'Aliases are intentionally omitted from list_commands, help and completion listings. Do not change groups without aliases or allow alias chaining.']),
}

def architect(candidate):
    symbol, path, rules = CONTRACTS[candidate['identifier']]
    if candidate['evidence']['path'] != path or not candidate['evidence']['symbol'].startswith(symbol):
        raise ValueError('Contract does not match source anchor')
    return {'id': candidate['id'], 'title': candidate['title'], 'identifier': candidate['identifier'], 'family': candidate['family'], 'path': path, 'anchor': candidate['anchor'], 'requirements': rules, 'constraints': ['Keep existing source behavior by default.', 'Do not modify existing tests, dependencies or grader.', 'No network or credentials required.']}

def instruction(spec):
    return '# '+spec['title']+'\n\nImplement this new feature in the supplied Click checkout.\n\n## Requirements\n\n'+'\n'.join('- '+x for x in spec['requirements'])+'\n\n## Constraints\n\n'+'\n'.join('- '+x for x in spec['constraints'])+'\n'
