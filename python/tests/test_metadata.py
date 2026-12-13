"""The metadata model and the text rules of SPEC sections 2-4."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from serendipity_format import (
    Chapter,
    FormatError,
    Metadata,
    Producer,
    final_description,
    tags_length,
)
from serendipity_format._json import dumps, js_number
from serendipity_format.metadata import chapter_time, check

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def base(**changes) -> dict:
    data = json.loads((EXAMPLES / "valid" / "minimal-video" / "metadata.json").read_text())
    data.update(changes)
    return data


def codes(data) -> set[str]:
    return {i.code for i in check(data)}


class TestModel(unittest.TestCase):
    def test_round_trip_examples(self) -> None:
        for folder in sorted((EXAMPLES / "valid").iterdir()):
            with self.subTest(example=folder.name):
                text = (folder / "metadata.json").read_text(encoding="utf-8")
                self.assertEqual(Metadata.from_json(text).to_dict(), json.loads(text))

    def test_key_order_and_whole_numbers(self) -> None:
        m = Metadata(
            kind="video", producer=Producer(name="p"), created_at="2026-12-13T14:00:00Z",
            duration_seconds=600.0, title="t", description="d", tags=[], language="en",
            made_for_kids=False, contains_synthetic_media=True,
            chapters=[Chapter(start_seconds=0.0, title="a"), Chapter(start_seconds=60, title="b"),
                      Chapter(start_seconds=120.5, title="c")],
            extensions={"x-app": {"k": 1}},
        )
        data = m.to_dict()
        self.assertEqual(list(data), [
            "format_version", "kind", "producer", "created_at", "duration_seconds", "title",
            "description", "tags", "chapters", "language", "made_for_kids",
            "contains_synthetic_media", "x-app",
        ])
        self.assertIn('"duration_seconds": 600,', m.to_json())
        self.assertIn('"start_seconds": 120.5,', m.to_json())

    def test_from_dict_rejects_invalid(self) -> None:
        with self.assertRaises(FormatError) as caught:
            Metadata.from_dict(base(title=""))
        self.assertEqual([i.code for i in caught.exception.issues], ["metadata_schema"])

    def test_from_json_rejects_nan_and_bom(self) -> None:
        for text in ('{"duration_seconds": NaN}', "﻿{}"):
            with self.assertRaises(FormatError) as caught:
                Metadata.from_json(text)
            self.assertEqual(caught.exception.issues[0].code, "invalid_json")


class TestSchemaEdges(unittest.TestCase):
    def test_booleans_are_not_numbers(self) -> None:
        self.assertEqual(codes(base(format_version=True)), {"unsupported_format_version"})
        self.assertEqual(codes(base(duration_seconds=True)), {"metadata_schema"})

    def test_infinity_is_not_a_number(self) -> None:
        self.assertEqual(codes(base(duration_seconds=float("inf"))), {"metadata_schema"})

    def test_whole_float_is_version_one(self) -> None:
        self.assertEqual(codes(base(format_version=1.0)), set())

    def test_unicode_digits_do_not_match_backslash_d(self) -> None:
        self.assertEqual(codes(base(created_at="٢٠٢٦-12-13T14:00:00Z")), {"metadata_schema"})

    def test_x_keys_allowed_other_keys_not(self) -> None:
        self.assertEqual(codes(base(**{"x-farbound": [1, 2]})), set())
        self.assertEqual(codes(base(**{"X-Farbound": 1})), {"metadata_schema"})

    def test_two_chapters_is_a_schema_error(self) -> None:
        chapters = [{"start_seconds": 0, "title": "A"}, {"start_seconds": 300, "title": "B"}]
        self.assertEqual(codes(base(chapters=chapters)), {"metadata_schema"})


class TestJsNumbers(unittest.TestCase):
    def test_numbers_formatted_like_javascript(self) -> None:
        cases = {
            600.0: "600", 300.5: "300.5", 0.1: "0.1", 0.1 + 0.2: "0.30000000000000004",
            1e-6: "0.000001", 1e-7: "1e-7", 1.5e-7: "1.5e-7", 1.5e16: "15000000000000000",
            1e20: "100000000000000000000", 1e21: "1e+21", 1.25e300: "1.25e+300",
            -0.0: "0", -2.5: "-2.5", float("inf"): "null",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(js_number(value), expected)

    def test_dumps_like_json_stringify(self) -> None:
        value = {"a": [], "b": {}, "c": [1, 2.0, "\ud800é"], "d": {"e": None, "f": True}}
        self.assertEqual(dumps(value), (
            '{\n  "a": [],\n  "b": {},\n  "c": [\n    1,\n    2,\n    "\\ud800é"\n  ],\n'
            '  "d": {\n    "e": null,\n    "f": true\n  }\n}\n'
        ))


class TestTextRules(unittest.TestCase):
    def test_tags_length_counts_quotes_and_commas(self) -> None:
        self.assertEqual(tags_length([]), 0)
        self.assertEqual(tags_length(["ambient"]), 7)
        self.assertEqual(tags_length(["ambient", "sleep music"]), 7 + 1 + 11 + 2)

    def test_tags_limit_is_inclusive(self) -> None:
        exactly = ["a" * 100] * 4 + ["b" * 96]  # 4*100 + 96 + 4 commas = 500
        self.assertEqual(tags_length(exactly), 500)
        self.assertEqual(codes(base(tags=exactly)), set())
        self.assertEqual(codes(base(tags=exactly[:-1] + ["b" * 97])), {"tags_too_long"})

    def test_chapter_times(self) -> None:
        self.assertEqual(chapter_time(0, False), "0:00")
        self.assertEqual(chapter_time(300.9, False), "5:00")
        self.assertEqual(chapter_time(3599, False), "59:59")
        self.assertEqual(chapter_time(65, True), "0:01:05")
        self.assertEqual(chapter_time(3725, True), "1:02:05")

    def test_final_description(self) -> None:
        chapters = [{"start_seconds": 0, "title": "A"}, {"start_seconds": 70, "title": "B"},
                    {"start_seconds": 3700, "title": "C"}]
        data = base(duration_seconds=4000, description="Hello.", chapters=chapters)
        self.assertEqual(final_description(data), "Hello.\n\n0:00:00 A\n0:01:10 B\n1:01:40 C")
        self.assertEqual(final_description(base(description="Hello.")), "Hello.")

    def test_chapter_rules(self) -> None:
        def with_starts(*starts, duration=600):
            chapters = [{"start_seconds": s, "title": "x"} for s in starts]
            return codes(base(chapters=chapters, duration_seconds=duration))

        self.assertEqual(with_starts(0, 10, 20, duration=30), set())
        self.assertEqual(with_starts(0, 10, 20, duration=29.9), {"invalid_chapters"})
        self.assertEqual(with_starts(0, 20, 20), {"invalid_chapters"})
        self.assertEqual(with_starts(0, 30, 20), {"invalid_chapters"})
        self.assertEqual(with_starts(0, 30, 600), {"invalid_chapters"})

    def test_description_limit_counts_chapter_lines(self) -> None:
        chapters = [{"start_seconds": s, "title": "x"} for s in (0, 100, 200)]
        lines = len("\n\n0:00 x\n1:40 x\n3:20 x")
        fits = base(description="a" * (5000 - lines), chapters=chapters)
        self.assertEqual(codes(fits), set())
        over = base(description="a" * (5001 - lines), chapters=chapters)
        self.assertEqual(codes(over), {"description_too_long"})

    def test_length_counts_code_points(self) -> None:
        self.assertEqual(codes(base(title="🎵" * 100)), set())
        self.assertEqual(codes(base(title="🎵" * 101)), {"metadata_schema"})


if __name__ == "__main__":
    unittest.main()
