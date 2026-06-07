# Changelog

All notable changes to this project are documented here.

The format follows the spirit of Keep a Changelog, and this project uses semantic versioning once releases are tagged.

## Unreleased

### Added

- Case filtering with `--case` glob patterns.
- Tag inclusion and exclusion with `--tag` and `--exclude-tag`.
- Strict variable checking with suite-level `strict_variables`, case-level overrides, and `--strict-variables`.
- JUnit XML report output with `--junit`.
- Result IDs and tags in JSON reports.
- Full usage and configuration documentation.
- GitHub Actions CI workflow.

### Changed

- Rewrote README content with stable English documentation and expanded CLI, schema, report, and CI sections.

## 0.1.0

### Added

- Initial CLI for rendering prompt templates and checking required text, forbidden text, regex matches, and maximum length.
- JSON report output.
- Optional YAML suite loading through the `yaml` extra.
