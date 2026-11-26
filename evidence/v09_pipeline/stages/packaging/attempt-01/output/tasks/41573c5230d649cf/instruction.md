# Configurable confirmation response vocabulary

Implement this new feature in the supplied Click checkout.

## Requirements

- Add keyword-only yes_tokens and no_tokens, each an iterable of strings or None. None retains the respective existing tokens (y, yes / n, no). Normalize tokens by strip and lower; reject strings as containers, empty sets, blank or non-string tokens, and overlap with ValueError before prompting.
- Recognize configured responses only, retry invalid input, and preserve default-on-empty, abort and err behavior. Display the first normalized affirmative and negative tokens in the default hint for custom vocabulary; uppercase the default token. When neither vocabulary is customized retain the original y/n display.
- Do not modify ordinary prompt behavior.

## Constraints

- Keep existing source behavior by default.
- Do not modify existing tests, dependencies or grader.
- No network or credentials required.
