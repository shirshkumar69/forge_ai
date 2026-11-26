# Opt-in timezone handling for parsed dates

Implement this new feature in the supplied Click checkout.

## Requirements

- Add keyword-only timezone_policy with values preserve (default), utc, or reject_naive; reject any other value with ValueError at construction.
- Apply the policy both to parsed strings and datetime objects. Preserve keeps values as before; utc attaches UTC to naive values without changing wall time; reject_naive raises BadParameter for naive values. Values with a non-None utcoffset retain their existing timezone in every mode.
- Keep the configured formats, parsing order and invalid-format errors unchanged.

## Constraints

- Keep existing source behavior by default.
- Do not modify existing tests, dependencies or grader.
- No network or credentials required.
