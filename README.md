# prompt-pulse

`prompt-pulse` is a small, practical CLI for regression-checking prompt templates before they reach an LLM call. It renders templates with named variable sets, validates the rendered text, and emits machine-readable reports for local development and CI.

It does not call model APIs, read secrets, or require an API key. That makes it useful as a fast guardrail around prompt copy, variable wiring, and template drift.

## Features

- Render Python `str.format` prompt templates with one or many variable sets.
- Compare multiple template variants inside one case.
- Check required substrings, forbidden substrings, regex matches, and maximum length.
- Filter runs with `--case` glob patterns, `--tag`, and `--exclude-tag`.
- Optional strict variable checks for unused input keys.
- JSON reports for scripts and dashboards.
- JUnit XML reports for GitHub Actions, GitLab CI, Jenkins, CircleCI, and other CI systems.
- JSON by default, optional YAML suite loading with `prompt-pulse[yaml]`.

## Installation

Python 3.10+ is required.

```bash
pip install prompt-pulse
```

For local development from this repository:

```bash
pip install -e ".[dev]"
```

YAML suites require the optional extra:

```bash
pip install -e ".[yaml]"
```

## Quick Start

Run the example suite:

```bash
prompt-pulse examples/cases.json --pretty
```

Write a JSON report and a JUnit XML report:

```bash
prompt-pulse examples/cases.json \
  --output report.json \
  --junit junit.xml \
  --pretty
```

Run only smoke cases and skip work in progress:

```bash
prompt-pulse examples/cases.json --tag smoke --exclude-tag wip
```

Run cases by name:

```bash
prompt-pulse examples/cases.json --case "summary_*"
```

Enable strict variable checking from the CLI:

```bash
prompt-pulse examples/cases.json --strict-variables
```

## Configuration Schema

A suite file is a JSON or YAML object with a required `cases` list.

```json
{
  "strict_variables": false,
  "cases": [
    {
      "name": "welcome_prompt",
      "tags": ["smoke", "copy"],
      "template": "Hello {name}, welcome to {product}.",
      "variables": {
        "name": "Ada",
        "product": "Prompt Pulse"
      },
      "checks": {
        "required": ["Hello", "Prompt Pulse"],
        "forbidden": ["password", "secret"],
        "regex": ["welcome to .+\\."],
        "max_length": 120
      }
    }
  ]
}
```

Top-level fields:

- `cases` is required and must be a list.
- `strict_variables` is optional. When `true`, unused variables produce render errors.

Case fields:

- `name` is optional. Defaults to `case_N`.
- `tags` is optional. Use a string or a list of strings.
- `template` defines one template string.
- `templates` defines multiple template variants as strings or `{ "name": "...", "template": "..." }` objects.
- `variables` is optional. Use an object, a named `{ "name": "...", "values": { ... } }` object, or a list of either form.
- `strict_variables` can override the top-level setting for one case.
- `checks.required` is a string or list of strings that must appear.
- `checks.forbidden` is a string or list of strings that must not appear.
- `checks.regex` is a string or list of regex patterns that must match.
- `checks.max_length` is a non-negative integer.

See [docs/CONFIG.md](docs/CONFIG.md) for the full schema and examples.

## CLI Options

```text
prompt-pulse CASE_FILE [--output report.json] [--junit junit.xml]
                       [--case GLOB] [--tag TAG] [--exclude-tag TAG]
                       [--strict-variables] [--pretty] [--no-rendered]
                       [--no-fail]
```

Filters are additive:

- Multiple `--case` values match if any glob matches the case name.
- Multiple `--tag` values match if the case has any requested tag.
- `--exclude-tag` removes matching cases after inclusion filters.
- Case and tag filters can be combined.

## CI Integration

Example GitHub Actions step:

```yaml
- name: Run prompt regression checks
  run: |
    prompt-pulse examples/cases.json \
      --output prompt-pulse-report.json \
      --junit prompt-pulse-junit.xml \
      --no-rendered
```

This repository also includes [.github/workflows/ci.yml](.github/workflows/ci.yml), which installs the package, runs `pytest`, and smoke-tests the example suite on Python 3.10 through 3.12.

## Exit Codes

- `0`: suite ran and all selected results passed.
- `1`: suite ran, but at least one result failed or errored.
- `2`: invalid input, malformed suite, unsupported file type, or unreadable case file.

Use `--no-fail` to force exit code `0` for failing checks while still writing reports.

## Report Format

The default output is JSON:

```json
{
  "summary": {
    "total": 1,
    "passed": 1,
    "failed": 0,
    "errored": 0
  },
  "results": [
    {
      "id": "welcome_prompt::default::default",
      "case": "welcome_prompt",
      "tags": ["smoke", "copy"],
      "template": "default",
      "variables": "default",
      "passed": true,
      "failures": [],
      "errors": [],
      "rendered": "Hello Ada, welcome to Prompt Pulse."
    }
  ]
}
```

Failure types include:

- `required_missing`
- `forbidden_present`
- `regex_missing`
- `invalid_regex`
- `too_long`

Render errors use `errors[].type = "render_error"` and include missing variables, unused variables in strict mode, and template formatting errors.

JUnit XML output is written with `--junit`. Each prompt result becomes a `<testcase>` with `<failure>`, `<error>`, and optional `<system-out>` nodes.

## Development

```bash
pip install -e ".[dev]"
pytest
python -m prompt_pulse examples/cases.json --pretty
```

Contribution notes are in [CONTRIBUTING.md](CONTRIBUTING.md).
