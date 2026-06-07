from __future__ import annotations

import json
import re
from fnmatch import fnmatchcase
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from typing import Any, Sequence
from xml.etree import ElementTree


class PulseInputError(ValueError):
    """Raised when a suite file is missing or malformed."""


@dataclass(frozen=True)
class TemplateSpec:
    name: str
    template: str


@dataclass(frozen=True)
class VariableSpec:
    name: str
    values: dict[str, Any]


def load_suite(path: str | Path) -> dict[str, Any]:
    """Load a JSON suite, or YAML when PyYAML is available."""
    suite_path = Path(path)
    if not suite_path.exists():
        raise PulseInputError(f"case file not found: {suite_path}")

    suffix = suite_path.suffix.lower()
    raw = suite_path.read_text(encoding="utf-8")

    if suffix == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise PulseInputError(f"invalid JSON: {exc}") from exc
    elif suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-not-found]
        except ImportError as exc:
            raise PulseInputError(
                "YAML support requires PyYAML. Install with `pip install prompt-pulse[yaml]` "
                "or use a .json case file."
            ) from exc
        try:
            data = yaml.safe_load(raw)
        except Exception as exc:  # pragma: no cover - exact exception comes from PyYAML.
            raise PulseInputError(f"invalid YAML: {exc}") from exc
    else:
        raise PulseInputError("unsupported case file type; use .json, .yaml, or .yml")

    if not isinstance(data, dict):
        raise PulseInputError("case file must contain a JSON/YAML object")
    return data


def run_suite(
    suite: dict[str, Any],
    include_rendered: bool = True,
    case_filters: Sequence[str] | None = None,
    tag_filters: Sequence[str] | None = None,
    exclude_tag_filters: Sequence[str] | None = None,
    strict_variables: bool | None = None,
) -> dict[str, Any]:
    """Run all prompt checks and return a JSON-serializable report."""
    cases = suite.get("cases")
    if not isinstance(cases, list):
        raise PulseInputError("suite must contain a `cases` list")

    case_patterns = [pattern for pattern in case_filters or [] if pattern]
    tag_names = {tag for tag in tag_filters or [] if tag}
    excluded_tag_names = {tag for tag in exclude_tag_filters or [] if tag}
    suite_strict_variables = _bool_setting(suite.get("strict_variables", False), "suite `strict_variables`")
    if strict_variables is not None:
        suite_strict_variables = strict_variables

    results: list[dict[str, Any]] = []
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise PulseInputError(f"case #{index} must be an object")

        case_name = str(case.get("name") or f"case_{index}")
        case_tags = _normalize_tags(case.get("tags", []), case_name)
        if not _case_is_selected(case_name, case_tags, case_patterns, tag_names, excluded_tag_names):
            continue

        checks = _normalize_checks(case.get("checks", {}), case_name)
        templates = _normalize_templates(case, case_name)
        variables = _normalize_variables(case.get("variables", {}), case_name)
        case_strict_variables = _bool_setting(
            case.get("strict_variables", suite_strict_variables),
            f"case {case_name!r} `strict_variables`",
        )

        for template in templates:
            for variable_set in variables:
                results.append(
                    _run_one(
                        case_name=case_name,
                        case_tags=case_tags,
                        template=template,
                        variable_set=variable_set,
                        checks=checks,
                        include_rendered=include_rendered,
                        strict_variables=case_strict_variables,
                    )
                )

    summary = {
        "total": len(results),
        "passed": sum(1 for result in results if result["passed"]),
        "failed": sum(1 for result in results if result["failures"]),
        "errored": sum(1 for result in results if result["errors"]),
    }
    return {"summary": summary, "results": results}


def report_to_junit_xml(report: dict[str, Any], suite_name: str = "prompt-pulse") -> str:
    """Serialize a prompt-pulse report as JUnit XML for CI systems."""
    summary = report.get("summary", {})
    testsuite = ElementTree.Element(
        "testsuite",
        {
            "name": suite_name,
            "tests": str(summary.get("total", 0)),
            "failures": str(summary.get("failed", 0)),
            "errors": str(summary.get("errored", 0)),
            "skipped": "0",
            "time": "0",
        },
    )

    for result in report.get("results", []):
        testcase = ElementTree.SubElement(
            testsuite,
            "testcase",
            {
                "classname": str(result.get("case", "case")),
                "name": str(result.get("id") or _result_id(result)),
                "time": "0",
            },
        )
        for failure in result.get("failures", []):
            node = ElementTree.SubElement(
                testcase,
                "failure",
                {
                    "type": str(failure.get("type", "failure")),
                    "message": str(failure.get("message", "prompt check failed")),
                },
            )
            node.text = json.dumps(failure, ensure_ascii=False, sort_keys=True)
        for error in result.get("errors", []):
            node = ElementTree.SubElement(
                testcase,
                "error",
                {
                    "type": str(error.get("type", "error")),
                    "message": str(error.get("message", "prompt check errored")),
                },
            )
            node.text = json.dumps(error, ensure_ascii=False, sort_keys=True)
        if "rendered" in result:
            output = ElementTree.SubElement(testcase, "system-out")
            output.text = str(result["rendered"])

    return ElementTree.tostring(testsuite, encoding="unicode") + "\n"


def render_template(template: str, variables: dict[str, Any], *, strict_variables: bool = False) -> str:
    """Render a template with named variables and produce useful missing-key errors."""
    required_keys = {
        field_name.split(".", 1)[0].split("[", 1)[0]
        for _, field_name, _, _ in Formatter().parse(template)
        if field_name
    }
    missing = sorted(key for key in required_keys if key not in variables)
    if missing:
        raise PulseInputError(f"missing variables: {', '.join(missing)}")

    if strict_variables:
        unused = sorted(key for key in variables if key not in required_keys)
        if unused:
            raise PulseInputError(f"unused variables: {', '.join(unused)}")

    try:
        return template.format(**variables)
    except Exception as exc:
        raise PulseInputError(f"template render failed: {exc}") from exc


def check_rendered(rendered: str, checks: dict[str, Any]) -> list[dict[str, Any]]:
    """Return check failures for rendered prompt text."""
    failures: list[dict[str, Any]] = []

    for needle in checks["required"]:
        if needle not in rendered:
            failures.append(
                {
                    "type": "required_missing",
                    "expected": needle,
                    "message": f"required substring not found: {needle!r}",
                }
            )

    for needle in checks["forbidden"]:
        if needle in rendered:
            failures.append(
                {
                    "type": "forbidden_present",
                    "forbidden": needle,
                    "message": f"forbidden substring found: {needle!r}",
                }
            )

    for pattern in checks["regex"]:
        try:
            matched = re.search(pattern, rendered) is not None
        except re.error as exc:
            failures.append(
                {
                    "type": "invalid_regex",
                    "pattern": pattern,
                    "message": f"invalid regex {pattern!r}: {exc}",
                }
            )
            continue
        if not matched:
            failures.append(
                {
                    "type": "regex_missing",
                    "pattern": pattern,
                    "message": f"regex did not match: {pattern!r}",
                }
            )

    max_length = checks["max_length"]
    if max_length is not None and len(rendered) > max_length:
        failures.append(
            {
                "type": "too_long",
                "max_length": max_length,
                "actual_length": len(rendered),
                "message": f"rendered prompt length {len(rendered)} exceeds {max_length}",
            }
        )

    return failures


def _run_one(
    *,
    case_name: str,
    case_tags: list[str],
    template: TemplateSpec,
    variable_set: VariableSpec,
    checks: dict[str, Any],
    include_rendered: bool,
    strict_variables: bool,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "id": _result_id(
            {
                "case": case_name,
                "template": template.name,
                "variables": variable_set.name,
            }
        ),
        "case": case_name,
        "tags": case_tags,
        "template": template.name,
        "variables": variable_set.name,
        "passed": False,
        "failures": [],
        "errors": [],
    }

    try:
        rendered = render_template(template.template, variable_set.values, strict_variables=strict_variables)
    except PulseInputError as exc:
        result["errors"].append({"type": "render_error", "message": str(exc)})
        return result

    failures = check_rendered(rendered, checks)
    result["failures"] = failures
    result["passed"] = not failures
    if include_rendered:
        result["rendered"] = rendered
    return result


def _result_id(result: dict[str, Any]) -> str:
    return f"{result.get('case', 'case')}::{result.get('template', 'default')}::{result.get('variables', 'default')}"


def _case_is_selected(
    case_name: str,
    case_tags: list[str],
    case_patterns: Sequence[str],
    tag_names: set[str],
    excluded_tag_names: set[str],
) -> bool:
    if case_patterns and not any(fnmatchcase(case_name, pattern) for pattern in case_patterns):
        return False
    if tag_names and not tag_names.intersection(case_tags):
        return False
    if excluded_tag_names and excluded_tag_names.intersection(case_tags):
        return False
    return True


def _normalize_templates(case: dict[str, Any], case_name: str) -> list[TemplateSpec]:
    has_single = "template" in case
    has_many = "templates" in case
    if has_single and has_many:
        raise PulseInputError(f"case {case_name!r} cannot define both `template` and `templates`")
    if not has_single and not has_many:
        raise PulseInputError(f"case {case_name!r} must define `template` or `templates`")

    if has_single:
        template = case["template"]
        if not isinstance(template, str):
            raise PulseInputError(f"case {case_name!r} `template` must be a string")
        return [TemplateSpec(name="default", template=template)]

    templates = case["templates"]
    if not isinstance(templates, list) or not templates:
        raise PulseInputError(f"case {case_name!r} `templates` must be a non-empty list")

    normalized: list[TemplateSpec] = []
    for index, item in enumerate(templates, start=1):
        if isinstance(item, str):
            normalized.append(TemplateSpec(name=f"template_{index}", template=item))
            continue
        if not isinstance(item, dict):
            raise PulseInputError(f"case {case_name!r} template #{index} must be a string or object")
        name = str(item.get("name") or f"template_{index}")
        template = item.get("template")
        if not isinstance(template, str):
            raise PulseInputError(f"case {case_name!r} template {name!r} must include a string `template`")
        normalized.append(TemplateSpec(name=name, template=template))
    return normalized


def _normalize_variables(raw: Any, case_name: str) -> list[VariableSpec]:
    if raw is None:
        return [VariableSpec(name="default", values={})]
    if isinstance(raw, dict):
        if "values" in raw and isinstance(raw["values"], dict):
            return [VariableSpec(name=str(raw.get("name") or "default"), values=dict(raw["values"]))]
        return [VariableSpec(name="default", values=dict(raw))]
    if not isinstance(raw, list) or not raw:
        raise PulseInputError(f"case {case_name!r} `variables` must be an object or non-empty list")

    normalized: list[VariableSpec] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise PulseInputError(f"case {case_name!r} variable set #{index} must be an object")
        if "values" in item:
            values = item["values"]
            if not isinstance(values, dict):
                raise PulseInputError(f"case {case_name!r} variable set #{index} `values` must be an object")
            normalized.append(VariableSpec(name=str(item.get("name") or f"vars_{index}"), values=dict(values)))
        else:
            normalized.append(VariableSpec(name=f"vars_{index}", values=dict(item)))
    return normalized


def _normalize_checks(raw: Any, case_name: str) -> dict[str, Any]:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise PulseInputError(f"case {case_name!r} `checks` must be an object")

    required = _string_list(raw.get("required", []), "required", case_name)
    forbidden = _string_list(raw.get("forbidden", []), "forbidden", case_name)
    regex = _string_list(raw.get("regex", []), "regex", case_name)
    max_length = raw.get("max_length")
    if max_length is not None:
        if isinstance(max_length, bool) or not isinstance(max_length, int) or max_length < 0:
            raise PulseInputError(f"case {case_name!r} `max_length` must be a non-negative integer")

    return {
        "required": required,
        "forbidden": forbidden,
        "regex": regex,
        "max_length": max_length,
    }


def _normalize_tags(raw: Any, case_name: str) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    if not isinstance(raw, list):
        raise PulseInputError(f"case {case_name!r} `tags` must be a string or list")
    if not all(isinstance(item, str) for item in raw):
        raise PulseInputError(f"case {case_name!r} `tags` must contain only strings")
    return list(dict.fromkeys(raw))


def _bool_setting(value: Any, field_name: str) -> bool:
    if isinstance(value, bool):
        return value
    raise PulseInputError(f"{field_name} must be a boolean")


def _string_list(value: Any, field_name: str, case_name: str) -> list[str]:
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        raise PulseInputError(f"case {case_name!r} `checks.{field_name}` must be a string or list")
    if not all(isinstance(item, str) for item in value):
        raise PulseInputError(f"case {case_name!r} `checks.{field_name}` must contain only strings")
    return list(value)
