# Contributing

Thanks for improving `prompt-pulse`. The project aims to stay small, fast, and useful in developer workflows.

## Local Setup

```bash
python -m venv .venv
. .venv/Scripts/activate
pip install -e ".[dev]"
pytest
```

On macOS or Linux, activate with:

```bash
. .venv/bin/activate
```

## Development Guidelines

- Keep the CLI dependency-light. The core package should work with the Python standard library.
- Preserve deterministic JSON output fields when possible.
- Add tests for new checks, report fields, and CLI flags.
- Prefer small, composable features over integrations that require secrets or network access.
- Do not include rendered prompts in test fixtures when they contain private or customer-specific text.

## Testing

Run the full test suite:

```bash
pytest
```

Smoke-test the example suite:

```bash
python -m prompt_pulse examples/cases.json --pretty
```

## Documentation

Update the README when a user-facing command, schema field, exit code, or report field changes. Add deeper examples to `docs/CONFIG.md` or `docs/USAGE.md`.

## Release Notes

Update `CHANGELOG.md` under the `Unreleased` heading for any user-visible change.
