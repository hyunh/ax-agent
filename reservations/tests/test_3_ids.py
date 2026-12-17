"""ID 검사(reservations): PICKUP 기능의 ID가 매핑(notes/FEATURE_MAP.md)과 테스트 주석에서 맞는지 본다.

공통 로직은 catalog/tests/ids.py에 있다. PICKUP 행이 아직 없으면(테스트를 만들기 전) 건너뛰어 통과한다.
"""

from django.test import SimpleTestCase

from catalog.tests import ids

DOMAINS = ("PICKUP",)
TEST_DIRS = ("reservations/tests",)


class PickupIdCheckTests(SimpleTestCase):
    def test_map_ids_have_valid_format_and_are_unique(self):
        problems = ids.check_rows(ids.load_map(), DOMAINS)
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_map_and_test_comments_agree(self):
        problems = ids.check_against_tests(ids.load_map(), ids.scan_tests(TEST_DIRS), DOMAINS)
        self.assertEqual(problems, [], "\n" + "\n".join(problems))
