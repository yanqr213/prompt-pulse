# Configuration

`prompt-pulse` suites are JSON by default. YAML is also supported when `PyYAML` is installed through the `yaml` extra.

```bash
pip install -e ".[yaml]"
```

## Suite Object

```json
{
  "strict_variables": false,
  "cases": []
}
```

Fields:

- `cases` is required. It must be a list of case objects.
- `strict_variables` is optional. It must be a boolean. When `true`, every variable key must be used by the rendered template.

## Case Object

```json
{
  "name": "support_reply",
  "tags": ["smoke", "support"],
  "template": "Reply to {customer_name} about {topic}.",
  "variables": {
    "customer_name": "Ada",
    "topic": "billing"
  },
  "strict_variables": false,
  "checks": {
    "required": ["Reply", "billing"],
    "forbidden": ["guarantee"],
    "regex": ["Reply to .+ about .+\\."],
    "max_length": 180
  }
}
```

Fields:

- `name`: optional string-like value. Defaults to `case_N`.
- `tags`: optional string or list of strings.
- `template`: a single Python `str.format` template string.
- `templates`: multiple templates. Use this instead of `template`.
- `variables`: optional variable values. Defaults to `{}`.
- `strict_variables`: optional boolean that overrides the suite-level setting.
- `checks`: optional object. Defaults to no checks.

`template` and `templates` are mutually exclusive.

## Multiple Templates

```json
{
  "name": "summary_template_compare",
  "templates": [
    {
      "name": "brief",
      "template": "Write a {tone} summary about {topic}."
    },
    {
      "name": "guarded",
      "template": "Write a {tone} summary about {topic}. Do not invent facts."
    }
  ],
  "variables": {
    "tone": "clear",
    "topic": "release notes"
  }
}
```

String entries are also valid:

```json
{
  "templates": [
    "Write a {tone} summary about {topic}.",
    "Write a {tone} summary about {topic}. Do not invent facts."
  ]
}
```

Unnamed template strings are reported as `template_1`, `template_2`, and so on.

## Multiple Variable Sets

```json
{
  "variables": [
    {
      "name": "release_notes",
      "values": {
        "tone": "clear",
        "topic": "release notes"
      }
    },
    {
      "name": "support_reply",
      "values": {
        "tone": "friendly",
        "topic": "a customer support reply"
      }
    }
  ]
}
```

Plain objects are also valid inside the list:

```json
{
  "variables": [
    { "tone": "clear", "topic": "docs" },
    { "tone": "friendly", "topic": "support" }
  ]
}
```

Unnamed variable sets are reported as `vars_1`, `vars_2`, and so on.

## Checks

```json
{
  "checks": {
    "required": ["summary"],
    "forbidden": ["password"],
    "regex": ["^Write a .+"],
    "max_length": 200
  }
}
```

Rules:

- `required`: every listed substring must appear in the rendered text.
- `forbidden`: no listed substring may appear in the rendered text.
- `regex`: every listed regex must match the rendered text.
- `max_length`: rendered text length must be less than or equal to this value.

String fields may be written as a single string instead of a list.

## Strict Variables

Strict variables catch stale or misspelled input keys:

```json
{
  "strict_variables": true,
  "cases": [
    {
      "name": "strict_example",
      "template": "Hello {name}",
      "variables": {
        "name": "Ada",
        "unused": "this causes a render_error"
      }
    }
  ]
}
```

Use the CLI flag `--strict-variables` to enable strict mode for a run without editing the suite file.

## Filtering

Filtering is CLI-only and does not change the suite file:

```bash
prompt-pulse cases.json --case "summary_*" --tag regression --exclude-tag wip
```

Selection rules:

- `--case` accepts glob patterns matched against case names.
- `--tag` includes cases with at least one requested tag.
- `--exclude-tag` removes cases with any excluded tag.
- When filters produce no selected cases, the report has `summary.total = 0` and exits successfully.
