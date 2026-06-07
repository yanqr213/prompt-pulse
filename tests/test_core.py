from xml.etree import ElementTree

import pytest

from prompt_pulse.cli import main
from prompt_pulse.core import PulseInputError, check_rendered, render_template, report_to_junit_xml, run_suite


def test_run_suite_expands_templates_and_variable_sets():
    suite = {
        "cases": [
            {
                "name": "compare",
                "tags": ["smoke"],
                "templates": [
                    {"name": "short", "template": "Write a {tone} summary about {topic}."},
                    {"name": "guarded", "template": "Write a {tone} summary about {topic}. Do not invent facts."},
                ],
                "variables": [
                    {"name": "docs", "values": {"tone": "clear", "topic": "docs"}},
                    {"name": "support", "values": {"tone": "kind", "topic": "support"}},
                ],
                "checks": {
                    "required": ["summary"],
                    "forbidden": ["password"],
                    "max_length": 100,
                },
            }
        ]
    }

    report = run_suite(suite)

    assert report["summary"] == {"total": 4, "passed": 4, "failed": 0, "errored": 0}
    assert {result["template"] for result in report["results"]} == {"short", "guarded"}
    assert {result["variables"] for result in report["results"]} == {"docs", "support"}
    assert {tuple(result["tags"]) for result in report["results"]} == {("smoke",)}


def test_check_rendered_reports_all_failure_types():
    failures = check_rendered(
        "Hello Ada. This text includes a password and is long.",
        {
            "required": ["Prompt Pulse"],
            "forbidden": ["password"],
            "regex": [r"^Goodbye"],
            "max_length": 20,
        },
    )

    assert [failure["type"] for failure in failures] == [
        "required_missing",
        "forbidden_present",
        "regex_missing",
        "too_long",
    ]


def test_render_template_reports_missing_variables():
    with pytest.raises(PulseInputError, match="missing variables: product"):
        render_template("Hello {name}, welcome to {product}.", {"name": "Ada"})


def test_render_template_can_enforce_strict_variables():
    with pytest.raises(PulseInputError, match="unused variables: unused"):
        render_template("Hello {name}", {"name": "Ada", "unused": "extra"}, strict_variables=True)


def test_run_suite_strict_variables_can_be_enabled_per_suite():
    suite = {
        "strict_variables": True,
        "cases": [
            {
                "name": "extra_vars",
                "template": "Hello {name}",
                "variables": {"name": "Ada", "unused": "extra"},
            }
        ],
    }

    report = run_suite(suite)

    assert report["summary"] == {"total": 1, "passed": 0, "failed": 0, "errored": 1}
    assert "unused variables: unused" in report["results"][0]["errors"][0]["message"]


def test_run_suite_records_render_errors_without_crashing():
    suite = {
        "cases": [
            {
                "name": "bad_vars",
                "template": "Hello {name}",
                "variables": {},
                "checks": {"required": ["Hello"]},
            }
        ]
    }

    report = run_suite(suite)

    assert report["summary"] == {"total": 1, "passed": 0, "failed": 0, "errored": 1}
    assert report["results"][0]["errors"][0]["type"] == "render_error"


def test_run_suite_can_omit_rendered_text():
    suite = {
        "cases": [
            {
                "name": "simple",
                "template": "Hello {name}",
                "variables": {"name": "Ada"},
                "checks": {"required": ["Hello"]},
            }
        ]
    }

    report = run_suite(suite, include_rendered=False)

    assert report["summary"]["passed"] == 1
    assert "rendered" not in report["results"][0]


def test_run_suite_filters_by_case_glob_and_tags():
    suite = {
        "cases": [
            {"name": "signup_smoke", "tags": ["smoke", "auth"], "template": "Sign up {name}", "variables": {"name": "Ada"}},
            {"name": "billing_regression", "tags": ["regression", "billing"], "template": "Bill {name}", "variables": {"name": "Grace"}},
            {"name": "auth_regression", "tags": ["regression", "auth"], "template": "Login {name}", "variables": {"name": "Lin"}},
        ]
    }

    report = run_suite(suite, case_filters=["*_regression"], tag_filters=["auth"])

    assert report["summary"]["total"] == 1
    assert report["results"][0]["case"] == "auth_regression"


def test_run_suite_can_exclude_tags():
    suite = {
        "cases": [
            {"name": "stable", "tags": ["smoke"], "template": "Hello"},
            {"name": "draft", "tags": ["smoke", "wip"], "template": "Hello"},
        ]
    }

    report = run_suite(suite, tag_filters=["smoke"], exclude_tag_filters=["wip"])

    assert report["summary"]["total"] == 1
    assert report["results"][0]["case"] == "stable"


def test_report_to_junit_xml_includes_failures_and_errors():
    report = {
        "summary": {"total": 2, "passed": 0, "failed": 1, "errored": 1},
        "results": [
            {
                "id": "one::default::default",
                "case": "one",
                "failures": [{"type": "required_missing", "message": "missing"}],
                "errors": [],
                "rendered": "Hello",
            },
            {
                "id": "two::default::default",
                "case": "two",
                "failures": [],
                "errors": [{"type": "render_error", "message": "bad"}],
            },
        ],
    }

    root = ElementTree.fromstring(report_to_junit_xml(report))

    assert root.attrib["tests"] == "2"
    assert root.attrib["failures"] == "1"
    assert root.attrib["errors"] == "1"
    assert root.findall(".//failure")[0].attrib["type"] == "required_missing"
    assert root.findall(".//error")[0].attrib["type"] == "render_error"


def test_cli_writes_json_and_junit_reports(tmp_path):
    case_file = tmp_path / "cases.json"
    output_file = tmp_path / "report.json"
    junit_file = tmp_path / "junit.xml"
    case_file.write_text(
        """
        {
          "cases": [
            {
              "name": "keep",
              "tags": ["smoke"],
              "template": "Hello {name}",
              "variables": { "name": "Ada" },
              "checks": { "required": ["Hello"] }
            },
            {
              "name": "skip",
              "tags": ["wip"],
              "template": "Hello"
            }
          ]
        }
        """,
        encoding="utf-8",
    )

    exit_code = main(
        [
            str(case_file),
            "--tag",
            "smoke",
            "--output",
            str(output_file),
            "--junit",
            str(junit_file),
        ]
    )

    assert exit_code == 0
    assert '"total": 1' in output_file.read_text(encoding="utf-8")
    assert ElementTree.fromstring(junit_file.read_text(encoding="utf-8")).attrib["tests"] == "1"


def test_invalid_suite_shape_raises_helpful_error():
    with pytest.raises(PulseInputError, match="`cases` list"):
        run_suite({"case": []})
