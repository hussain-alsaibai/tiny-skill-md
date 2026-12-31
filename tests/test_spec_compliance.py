"""Spec compliance: the Agent Skills spec must parse and validate cleanly.

The Agent Skills specification (https://agentskills.io/specification.md)
defines exactly six frontmatter fields:

    name           (required) lowercase alnum + hyphens, <= 64 chars
    description    (required) <= 1024 chars
    license        (optional)
    compatibility  (optional) <= 500 chars
    metadata       (optional) a map from string keys to string values
    allowed-tools  (optional) space-separated string, experimental

Until 2026-12-31, `tiny-skill-md` could not parse the spec's own example:
the `metadata:` block is an indented mapping, and the parser only knew how
to read an indented *sequence* below an empty value. It raised
`bad_yaml cannot parse line: '  author: example-org'` on the second line of
the spec's documented frontmatter.

The official reference validator is `skills-ref`:

    uv run --with skills-ref python -c \
      "from skills_ref.validator import validate; from pathlib import Path; \
       print(validate(Path('my-skill')))"

These tests pin the behaviour that keeps the two tools in agreement.
"""

from __future__ import annotations

import unittest

from tiny_skill_md import parse, score, validate

# The spec's own example, reproduced from the specification.
SPEC_EXAMPLE = """---
name: pdf-processing
description: Extracts text and tables from PDF files, fills PDF forms, and merges multiple PDFs. Use when working with PDF documents or when the user mentions PDFs, forms, or document extraction.
license: Apache-2.0
compatibility: Requires Python 3.14+ and uv
metadata:
  author: example-org
  version: "1.0"
allowed-tools: Bash(git:*) Bash(jq:*) Read
---

# PDF Processing

Body here.
"""

# The smallest skill the spec allows.
SPEC_MINIMAL = """---
name: minimal-skill
description: Does a small thing. Use when you need the small thing.
---

# Minimal

Body.
"""


class TestSpecParse(unittest.TestCase):
    def test_spec_example_parses_without_issues(self) -> None:
        doc = parse(SPEC_EXAMPLE)
        self.assertEqual(doc.issues, [], f"spec example produced issues: {doc.issues}")

    def test_spec_example_fields(self) -> None:
        fm = parse(SPEC_EXAMPLE).frontmatter
        self.assertEqual(fm["name"], "pdf-processing")
        self.assertEqual(fm["license"], "Apache-2.0")
        self.assertEqual(fm["compatibility"], "Requires Python 3.14+ and uv")
        self.assertEqual(fm["allowed-tools"], "Bash(git:*) Bash(jq:*) Read")

    def test_metadata_parses_as_a_mapping(self) -> None:
        fm = parse(SPEC_EXAMPLE).frontmatter
        self.assertIsInstance(fm["metadata"], dict)
        self.assertEqual(fm["metadata"]["author"], "example-org")
        self.assertEqual(fm["metadata"]["version"], "1.0")

    def test_minimal_spec_skill_parses(self) -> None:
        doc = parse(SPEC_MINIMAL)
        self.assertEqual(doc.issues, [])
        self.assertEqual(sorted(doc.frontmatter), ["description", "name"])

    def test_nested_metadata_block_is_not_bad_yaml(self) -> None:
        doc = parse(SPEC_EXAMPLE)
        self.assertNotIn("bad_yaml", [i.code for i in doc.issues])

    def test_metadata_scalar_is_coerced_to_string(self) -> None:
        # skills-ref parses `count: 3` as the string '3'. We must agree.
        fm = parse(
            "---\nname: skill-name\ndescription: A test.\n"
            "metadata:\n  author: org\n  count: 3\n---\n"
        ).frontmatter
        self.assertEqual(fm["metadata"], {"author": "org", "count": "3"})

    def test_deeper_nested_block_parses(self) -> None:
        fm = parse(
            "---\nname: skill-name\ndescription: A test.\n"
            "metadata:\n  author: org\n  extra:\n    nested: value\n---\n"
        ).frontmatter
        self.assertEqual(fm["metadata"]["extra"], {"nested": "value"})

    def test_malformed_nested_block_reports_bad_yaml_not_crash(self) -> None:
        doc = parse("---\nname: skill-name\ndescription: A test.\nmetadata:\n  author org\n---\n")
        self.assertIn("bad_yaml", [i.code for i in doc.issues])


class TestSpecValidate(unittest.TestCase):
    def test_spec_example_has_no_errors(self) -> None:
        doc = parse(SPEC_EXAMPLE)
        errors = [i for i in validate(doc) if i.severity == "error"]
        self.assertEqual(errors, [], f"spec example produced errors: {errors}")

    def test_compatibility_length_cap(self) -> None:
        doc = parse(
            "---\nname: skill-name\ndescription: A test.\n"
            f"compatibility: {'x' * 501}\n---\n"
        )
        codes = [i.code for i in validate(doc)]
        self.assertIn("compatibility_too_long", codes)

    def test_compatibility_at_the_cap_is_fine(self) -> None:
        doc = parse(
            "---\nname: skill-name\ndescription: A test.\n"
            f"compatibility: {'x' * 500}\n---\n"
        )
        codes = [i.code for i in validate(doc)]
        self.assertNotIn("compatibility_too_long", codes)

    def test_non_string_license_is_an_error(self) -> None:
        doc = parse("---\nname: skill-name\ndescription: A test.\nlicense:\n  - MIT\n---\n")
        codes = [i.code for i in validate(doc)]
        self.assertIn("bad_license_type", codes)

    def test_non_string_allowed_tools_is_an_error(self) -> None:
        doc = parse("---\nname: skill-name\ndescription: A test.\nallowed-tools:\n  - Bash\n---\n")
        codes = [i.code for i in validate(doc)]
        self.assertIn("bad_allowed_tools_type", codes)

    def test_nested_metadata_value_is_an_error(self) -> None:
        doc = parse(
            "---\nname: skill-name\ndescription: A test.\n"
            "metadata:\n  extra:\n    nested: value\n---\n"
        )
        codes = [i.code for i in validate(doc)]
        self.assertIn("bad_metadata_value", codes)

    def test_metadata_is_not_required(self) -> None:
        doc = parse(SPEC_MINIMAL)
        codes = [i.code for i in validate(doc)]
        self.assertNotIn("bad_metadata_type", codes)


class TestSpecScore(unittest.TestCase):
    """A spec-conformant skill must not be graded poorly for being spec-conformant.

    `triggers`, `tags`, `version` and `author` are OpenClaw extensions. The
    spec has none of them, so before this fix a strictly spec-conformant
    skill scored 45 / D -- 35 of the 100 points were reachable only through
    fields the spec does not define. The spec's own example is not an
    OpenClaw skill, and the tool exists to help people write skills.
    """

    def test_spec_example_is_not_graded_d_or_f(self) -> None:
        result = score(parse(SPEC_EXAMPLE))
        self.assertGreaterEqual(
            result["score"], 60,
            f"spec example scored {result['score']} / {result['grade']}",
        )

    def test_metadata_version_counts_as_a_version(self) -> None:
        result = score(parse(SPEC_EXAMPLE))
        self.assertEqual(result["components"]["version"], 10)

    def test_metadata_author_counts_as_an_author(self) -> None:
        result = score(parse(SPEC_EXAMPLE))
        self.assertEqual(result["components"]["meta"], 10)

    def test_use_when_description_earns_trigger_credit(self) -> None:
        # The spec has no `triggers` field; it folds the trigger into the
        # description ("Use when ...").
        result = score(parse(SPEC_EXAMPLE))
        self.assertGreater(result["components"]["triggers"], 0)

    def test_openclaw_style_skill_still_scores_the_same(self) -> None:
        openclaw = """---
name: pdf-processing
description: Extracts text and tables from PDF files. Use when working with PDFs.
license: Apache-2.0
version: 1.0.0
author: example-org
---

# PDF Processing

Body here.
"""
        spec_style = """---
name: pdf-processing
description: Extracts text and tables from PDF files. Use when working with PDFs.
license: Apache-2.0
metadata:
  author: example-org
  version: 1.0.0
---

# PDF Processing

Body here.
"""
        self.assertEqual(score(parse(openclaw))["score"], score(parse(spec_style))["score"])

    def test_empty_document_still_scores_near_zero(self) -> None:
        result = score(parse("# just a title\n"))
        self.assertLess(result["score"], 30)
        self.assertEqual(result["grade"], "F")

    def test_missing_frontmatter_still_scores_low(self) -> None:
        result = score(parse("# no frontmatter\n"))
        self.assertLess(result["score"], 50)


if __name__ == "__main__":
    unittest.main()
