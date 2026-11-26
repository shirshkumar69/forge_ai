# Bound completion suggestions

Implement this new feature in the supplied Click checkout.

## Requirements

- Add keyword-only completion_limit: int | None = None to ShellComplete construction. None means unlimited. Reject negative integers, booleans and non-integers with ValueError.
- get_completions returns at most that many CompletionItem objects, in original order with their metadata intact. Zero returns an empty list. The ordinary complete() path also respects the limit.
- Do not change the default completion behavior or existing completion methods.

## Constraints

- Keep existing source behavior by default.
- Do not modify existing tests, dependencies or grader.
- No network or credentials required.
