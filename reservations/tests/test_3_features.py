"""문제 3 픽업 예약 — 회귀 테스트(고치기 전후 모두 통과해야 한다).

맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
각 테스트 바로 위 주석은 그 테스트가 지키는 기능 이름(검증 기준 「지킬 기능」 표의 말)과 기능 ID · 테스트 ID다.
공통 조건: 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00.
픽업 날짜는 화~토요일로 잡는다 — 월요일 · 일요일은 휴무 요일 판단(재현 테스트 C1)이 걸려 있다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료: 확인 번호 P"

MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."


def over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupFeatureTests(TestCase):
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

    # 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_accepted_saves_reservation_and_notification(self):
        # 정답 데이터셋: 12-02(수) 11:00 2개 → 예약 완료, 예약 1건 + 알림 1건 (E1)
        before = saved_counts()  # Given: 아무것도 저장되지 않은 상태
        with frozen_now(NOW):  # When: 규칙을 모두 지킨 예약을 화면으로 보낸다
            seen = reserve(self.client, self.store, SLUG, 2, "2026-12-02", "11:00")
        self.assertEqual(before, {"reservations": 0, "notifications": 0})
        self.assert_result(seen, before, None)  # Then: 「예약 완료: 확인 번호 …」 + 예약 1건 · 알림 1건

    # 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_business_hours(self):
        # 정답 데이터셋 (시각 → 정답): 받는 값과 한 칸 넘은 값 양쪽
        rows = [("19:30", None), ("19:31", MSG_HOURS), ("08:00", None), ("07:59", MSG_HOURS)]
        for pickup_time, want in rows:
            with self.subTest(pickup_time=pickup_time):
                before = saved_counts()  # Given: 12-02(수), 2개
                with frozen_now(NOW):  # When
                    seen = reserve(self.client, self.store, SLUG, 2, "2026-12-02", pickup_time)
                self.assert_result(seen, before, want)  # Then

    # 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_at_least_two_hours_ahead(self):
        # 지금 14:00 → 정확히 2시간 뒤 16:00은 받고, 1분 앞 15:59는 안내
        rows = [("16:00", None), ("15:59", MSG_LEAD)]
        for pickup_time, want in rows:
            with self.subTest(pickup_time=pickup_time):
                before = saved_counts()  # Given: 오늘 12-01(화), 2개
                with frozen_now(NOW):  # When
                    seen = reserve(self.client, self.store, SLUG, 2, "2026-12-01", pickup_time)
                self.assert_result(seen, before, want)  # Then

    # 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        # 오늘 12-01 → 7일째 12-08(화)은 받고, 8일째 12-09(수)는 안내
        rows = [("2026-12-08", None), ("2026-12-09", MSG_DAYS)]
        for pickup_date, want in rows:
            with self.subTest(pickup_date=pickup_date):
                before = saved_counts()  # Given: 11:00, 2개
                with frozen_now(NOW):  # When
                    seen = reserve(self.client, self.store, SLUG, 2, pickup_date, "11:00")
                self.assert_result(seen, before, want)  # Then

    # 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # 정답 데이터셋 (날짜, 수량 → 정답): 받는 값 1 · 10과 한 칸 넘은 값 0 · 11
        rows = [("2026-12-02", 10, None), ("2026-12-03", 11, MSG_QTY), ("2026-12-04", 1, None), ("2026-12-05", 0, MSG_QTY)]
        for pickup_date, quantity, want in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()  # Given: 날짜마다 따로(하루 한도가 섞이지 않게), 11:00
                with frozen_now(NOW):  # When
                    seen = reserve(self.client, self.store, SLUG, quantity, pickup_date, "11:00")
                self.assert_result(seen, before, want)  # Then

    # 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_daily_limit_same_time(self):
        # (날짜, 먼저 있던 11:00 예약 수량들, 이번 11:00 수량, 정답) — 한도 12개, 같은 시각이라 고치기 전후 같다
        rows = [
            ("2026-12-02", [10], 3, over(2)),  # 10 + 3 > 12
            ("2026-12-03", [10], 2, None),  # 10 + 2 = 12 (한도를 딱 채운다)
            ("2026-12-04", [10, 2], 1, over(0)),  # 12 + 1 > 12 (남은 수량 0)
        ]
        for pickup_date, prior, quantity, want in rows:
            with self.subTest(prior=sum(prior), quantity=quantity):
                with frozen_now(NOW):
                    for prior_quantity in prior:  # Given: 먼저 있던 예약
                        reserve(self.client, self.store, SLUG, prior_quantity, pickup_date, "11:00")
                    before = saved_counts()
                    seen = reserve(self.client, self.store, SLUG, quantity, pickup_date, "11:00")  # When
                self.assert_result(seen, before, want)  # Then

    # 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        # 우선순위: 수량(RP5) → 날짜 범위(RP4) → 휴무(RP1) → 영업시간(RP2) → 2시간(RP3) → 한도(RP6)
        # (설명, 먼저 있던 예약 [(날짜, 시각, 수량)], 이번 예약 (날짜, 시각, 수량), 정답)
        rows = [
            ("수량 + 날짜 범위", [], ("2026-12-09", "11:00", 11), MSG_QTY),
            ("날짜 범위 + 휴무(월요일) + 영업시간", [], ("2026-12-14", "07:00", 2), MSG_DAYS),
            ("영업시간 + 2시간", [], ("2026-12-01", "07:00", 2), MSG_HOURS),
            ("2시간 + 한도", [("2026-12-01", "16:00", 10)], ("2026-12-01", "15:00", 3), MSG_LEAD),
        ]
        for what, prior, (pickup_date, pickup_time, quantity), want in rows:
            with self.subTest(what):
                with frozen_now(NOW):
                    for prior_date, prior_time, prior_quantity in prior:  # Given: 먼저 있던 예약
                        reserve(self.client, self.store, SLUG, prior_quantity, prior_date, prior_time)
                    before = saved_counts()
                    seen = reserve(self.client, self.store, SLUG, quantity, pickup_date, pickup_time)  # When
                self.assert_result(seen, before, want)  # Then: 안내 하나, 저장 0건
