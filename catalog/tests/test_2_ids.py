"""ID 검사(catalog): CATALOG · PRICING · COMMON 기능의 ID가 매핑(notes/FEATURE_MAP.md)과 테스트 주석에서 맞는지 본다."""

from django.test import SimpleTestCase

from . import ids

DOMAINS = ("CATALOG", "PRICING", "COMMON")
TEST_DIRS = ("catalog/tests",)

GOOD = """
| 기능 ID | 기능 | 코드 | 테스트 | 기준 |
|---|---|---|---|---|
| F-PRICING-001 | 기능 | `a.py:f` | T-PRICING-001-FUNC-001 → test_a<br>T-PRICING-001-INT-001 → test_b | P1 |
| F-PRICING-002 | 테스트 전인 기능 | `a.py:g` | | P2 |
"""


class IdCheckOnRealFilesTests(SimpleTestCase):
    def test_map_ids_have_valid_format_and_are_unique(self):
        problems = ids.check_rows(ids.load_map(), DOMAINS)
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_map_and_test_comments_agree(self):
        problems = ids.check_against_tests(ids.load_map(), ids.scan_tests(TEST_DIRS), DOMAINS)
        self.assertEqual(problems, [], "\n" + "\n".join(problems))


class IdCheckDetectsMistakesTests(SimpleTestCase):
    """검사 로직이 실수를 실제로 잡는지 가짜 매핑으로 본다."""

    def rows(self, text):
        return ids.parse_map(text)

    def test_good_map_passes_and_empty_test_cell_is_skipped(self):
        self.assertEqual(ids.check_rows(self.rows(GOOD), DOMAINS), [])

    def test_bad_feature_id_format(self):
        bad = GOOD.replace("F-PRICING-001", "F-PRICING-1")
        self.assertTrue(any("형식" in p for p in ids.check_rows(self.rows(bad), DOMAINS)))

    def test_unknown_domain(self):
        bad = GOOD.replace("F-PRICING-001", "F-PRICE-001")
        self.assertTrue(any("형식" in p for p in ids.check_rows(self.rows(bad), DOMAINS)))

    def test_duplicate_feature_id(self):
        bad = GOOD.replace("F-PRICING-002", "F-PRICING-001")
        self.assertTrue(any("두 번 나온다" in p for p in ids.check_rows(self.rows(bad), DOMAINS)))

    def test_test_id_number_differs_from_feature(self):
        bad = GOOD.replace("T-PRICING-001-INT-001", "T-PRICING-002-INT-001")
        self.assertTrue(any("다르다" in p for p in ids.check_rows(self.rows(bad), DOMAINS)))

    def test_bad_test_id_type(self):
        bad = GOOD.replace("T-PRICING-001-INT-001", "T-PRICING-001-UNIT-001")
        self.assertTrue(any("형식" in p for p in ids.check_rows(self.rows(bad), DOMAINS)))

    def test_duplicate_test_id(self):
        bad = GOOD.replace("T-PRICING-001-INT-001", "T-PRICING-001-FUNC-001")
        self.assertTrue(any("두 번 나온다" in p for p in ids.check_rows(self.rows(bad), DOMAINS)))

    def test_comment_id_differs_from_map(self):
        scanned = [
            {"name": "test_a", "path": "x.py", "ids": ["F-PRICING-001", "T-PRICING-001-FUNC-009"]},
            {"name": "test_b", "path": "x.py", "ids": []},
        ]
        problems = ids.check_against_tests(self.rows(GOOD), scanned, DOMAINS)
        self.assertTrue(any("T-PRICING-001-FUNC-009" in p and "다르다" in p for p in problems))

    def test_comment_id_missing_from_map(self):
        scanned = [
            {"name": "test_a", "path": "x.py", "ids": []},
            {"name": "test_b", "path": "x.py", "ids": []},
            {"name": "test_c", "path": "x.py", "ids": ["T-PRICING-005-FUNC-001"]},
        ]
        problems = ids.check_against_tests(self.rows(GOOD), scanned, DOMAINS)
        self.assertTrue(any("매핑에 없다" in p for p in problems))

    def test_mapped_test_name_missing_in_code(self):
        problems = ids.check_against_tests(self.rows(GOOD), [], DOMAINS)
        self.assertTrue(any("테스트 파일에 없다" in p for p in problems))
