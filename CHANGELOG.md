# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-31

### Fixed — the spec's own example now parses

The [Agent Skills specification](https://agentskills.io/specification.md)
defines `metadata` as "a map from string keys to string values", and its
worked example ships one:

```yaml
metadata:
  author: example-org
  version: "1.0"
```

This parser could not read it. An empty value was only ever followed by an
indented **sequence**, so the first indented *mapping* line raised:

```
bad_yaml cannot parse line: '  author: example-org'
```

`_parse_block()` now resolves a block's shape at close time and recurses, so
nested mappings, sequences and block scalars all parse. A malformed nested
block is reported as `bad_yaml` instead of raising.

### Fixed — a spec-conformant skill is no longer graded poorly for it

`triggers`, `tags`, `version` and `author` are OpenClaw extensions. The spec
has none of them. So a strictly spec-conformant skill scored **45 / D**,
because 35 of the 100 points were only reachable through fields the spec does
not define — including the spec's own worked example, graded "poorly" by the
tool that exists to help people write spec-conformant skills.

The same points are now reachable through the places the spec actually
defines:

- `version` may live in `metadata.version`. The spec's example writes
  `version: "1.0"`, so a dotted version counts — requiring full semver there
  would impose a rule the spec never states.
- `author` may live in `metadata.author`.
- a description containing a **"use when …"** clause earns trigger credit,
  because that is how the spec expresses a trigger. There is no `triggers`
  field to put it in.

A skill written the OpenClaw way and the same skill written the spec way now
score identically. The documented component breakdown (30/15/10/10/25/10) is
unchanged.

### Added

- **Validation for the spec's optional fields.** `license`, `compatibility`
  and `allowed-tools` must be strings; `compatibility` is capped at 500
  characters, the spec's own limit; `metadata` must be a mapping whose values
  are strings.
- **`tests/test_spec_compliance.py`** — 22 tests pinning the spec's worked
  example, its minimal skill, the coercion behaviour, the new validation
  rules and the spec-aware scoring.

### Changed

- The README documents the spec field set, the spec-aware scoring rules and
  the four new validation codes.

## [0.1.0] - 2026-12-30

### Added

- Initial release: zero-dependency `SKILL.md` parser, validator and quality
  scorer, with CI across Python 3.8–3.12 and a version-consistency test.
