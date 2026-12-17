"""문제 3 픽업 예약 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

맞다고 볼 값은 업무 규칙(docs/rules-3.md)이 정한 결과다. 지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 베끼지 않는다.
공통 조건: 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료: 확인 번호 P"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."


def over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupProblemTests(TestCase):
    def setUp(self):
        # Given(공통): 본점(08:00~20:00, 월요일 휴무) · 호두 깜빠뉴 · 본점 하루 한도 12개
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def assert_result(self, seen, before, want):
        """want가 None이면 예약 완료(예약 1건 · 알림 1건 저장), 문구면 그 안내로 거절(저장 0건)."""
        added = 0 if want else 1
        if want:
            self.assertEqual(seen["message"], want)
        else:
            self.assertTrue(seen["message"].startswith(DONE), seen["message"])
        self.assertEqual(
            saved_counts(),
            {"reservations": before["reservations"] + added, "notifications": before["notifications"] + added},
        )

    # 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_and_other_day_accepted(self):
        # 정답 데이터셋 (픽업 날짜 → 정답): 월요일(휴무)은 거절, 일요일은 예약 완료 (E2 · E3)
        rows = [("2026-12-07", MSG_CLOSED), ("2026-12-06", None)]
        for pickup_date, want in rows:
            with self.subTest(pickup_date=pickup_date):
                before = saved_counts()  # Given: 11:00, 2개
                with frozen_now(NOW):  # When
                    seen = reserve(self.client, self.store, SLUG, 2, pickup_date, "11:00")
                self.assert_result(seen, before, want)  # Then

    # 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        # (이번 예약 날짜, 먼저 있던 11:00 예약 [(날짜, 수량)], 이번 12:00 수량, 정답) — 한도 12개 (E8 · E9)
        rows = [
            ("2026-12-02", [("2026-12-02", 10)], 3, over(2)),  # 10 + 3 > 12
            ("2026-12-03", [("2026-12-03", 10)], 2, None),  # 10 + 2 = 12 (딱 채운다)
            ("2026-12-04", [("2026-12-05", 10)], 10, None),  # 다른 날 10개는 세지 않는다: 0 + 10 <= 12
        ]
        for pickup_date, prior, quantity, want in rows:
            with self.subTest(pickup_date=pickup_date, quantity=quantity):
                with frozen_now(NOW):
                    for prior_date, prior_quantity in prior:  # Given: 먼저 있던 11:00 예약
                        reserve(self.client, self.store, SLUG, prior_quantity, prior_date, "11:00")
                    before = saved_counts()
                    seen = reserve(self.client, self.store, SLUG, quantity, pickup_date, "12:00")  # When: 시각만 다르게
                self.assert_result(seen, before, want)  # Then
