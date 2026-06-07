# Usage

## Basic Run

```bash
prompt-pulse examples/cases.json
```

The command prints JSON to stdout. Add `--pretty` for readable formatting:

```bash
prompt-pulse examples/cases.json --pretty
```

## Write Reports

```bash
prompt-pulse examples/cases.json \
  --output prompt-pulse-report.json \
  --junit prompt-pulse-junit.xml
```

`--output` writes the normal JSON report. `--junit` writes a CI-friendly XML report in addition to JSON.

## Hide Rendered Prompt Text

Rendered prompt text can contain sensitive product copy or large prompt bodies. Omit it from JSON and JUnit output with:

```bash
prompt-pulse examples/cases.json --no-rendered
```

## Focus a Local Run

Run one family of cases by name:

```bash
prompt-pulse examples/cases.json --case "summary_*"
```

Run smoke tests:

```bash
prompt-pulse examples/cases.json --tag smoke
```

Skip work-in-progress cases:

```bash
prompt-pulse examples/cases.json --exclude-tag wip
```

Filters can be combined:

```bash
prompt-pulse examples/cases.json --case "*_prompt" --tag smoke --exclude-tag flaky
```

## Strict Variable Mode

Strict mode fails when a variable set contains keys that are not used by the template:

```bash
prompt-pulse examples/cases.json --strict-variables
```

This is useful when templates and variable payloads evolve separately.

## CI Pattern

Recommended CI command:

```bash
prompt-pulse examples/cases.json \
  --output artifacts/prompt-pulse-report.json \
  --junit artifacts/prompt-pulse-junit.xml \
  --no-rendered
```

The command exits with `1` if any selected result fails or errors. CI systems can upload both artifacts and parse the JUnit XML file.

## Exit Codes

- `0`: all selected results passed, or failures were ignored with `--no-fail`.
- `1`: one or more selected results failed or errored.
- `2`: invalid command input or invalid suite file.

## Python Module Entry Point

The CLI can also be invoked as a module:

```bash
python -m prompt_pulse examples/cases.json --pretty
```
