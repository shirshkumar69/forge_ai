# Assert acceptable exit codes in CLI tests

Implement this new feature in the supplied Click checkout.

## Requirements

- Add keyword-only expected_exit_codes: Iterable[int] | None = None to CliRunner.invoke. Consume an iterable once before invoking the command; reject an empty iterable, booleans and non-integer entries with ValueError.
- When specified, return the ordinary Result if its actual exit code is accepted. Otherwise raise AssertionError containing the actual code and the sorted allowed codes, after restoring isolated streams. Do not pass this argument to the command.
- None preserves existing result and exception behavior; catch_exceptions=False still propagates underlying exceptions.

## Constraints

- Keep existing source behavior by default.
- Do not modify existing tests, dependencies or grader.
- No network or credentials required.
