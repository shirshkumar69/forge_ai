# Support explicit command aliases

Implement this new feature in the supplied Click checkout.

## Requirements

- Add keyword-only command_aliases: Mapping[str, str] | None = None to Group construction. Copy the mapping. Each nonempty alias must be distinct from real command names and target an already registered canonical command; reject invalid mappings and later registration under an alias with ValueError.
- Resolve aliases in get_command and normal CLI invocation, including existing token normalization. Use the canonical command name as the resolved name and in ctx.invoked_subcommand. Canonical and alias execution must preserve arguments.
- Aliases are intentionally omitted from list_commands, help and completion listings. Do not change groups without aliases or allow alias chaining.

## Constraints

- Keep existing source behavior by default.
- Do not modify existing tests, dependencies or grader.
- No network or credentials required.
