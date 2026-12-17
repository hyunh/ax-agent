"""문제 2 회원가 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTests(TestCase):
    # 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_matches_detail(self):
        category = make_category()  # Given: 골드 등급, 정답 데이터셋 한 줄마다 상품 하나, 2개씩
        # 정가 → 규칙으로 계산한 회원가 · 합계: 4,350 → 3,915 → 3,910, 3,910 × 2 = 7,820 / 4,340 → 3,906 → 3,900, × 2 = 7,800
        for price, unit, total in [(4350, "3,910원", "7,820원"), (4340, "3,900원", "7,800원")]:
            with self.subTest(price=price):
                slug = make_product(f"빵{price}", category, price=price).slug
                seen = screen_prices(self.client, slug, quantity=2, tier="gold")  # When: 담아서 주문한다
                self.assertEqual(seen["cart_unit"], seen["detail"], f"정가 {price}원: 장바구니 단가 {seen['cart_unit']} · 상세 회원가 {seen['detail']}")  # Then
                self.assertEqual(seen["cart_unit"], unit, f"정가 {price}원: 장바구니 단가 「{unit}」여야 하는데 「{seen['cart_unit']}」")
                self.assertEqual(seen["cart_total"], seen["order_total"], f"정가 {price}원: 장바구니 합계 {seen['cart_total']} · 주문 금액 {seen['order_total']}")
                self.assertEqual(seen["cart_total"], total, f"정가 {price}원: 장바구니 합계 「{total}」여야 하는데 「{seen['cart_total']}」")

    # 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_follow_rate_setting(self):
        category = make_category()  # Given: 정가 4,350원 상품, 할인율을 테스트 안에서만 15%로 덮어쓴다
        slug = make_product("호두 깜빠뉴", category, price=4350).slug
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(self.client, slug, quantity=2, tier="gold")  # When: 골드 등급으로 화면을 연다
        report = follow_report(seen)  # Then: 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원, 배너 「골드 회원 15% 할인」을 다섯 곳이 따른다
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, 5, describe_follow(report))

    # 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_single_setting_read(self):
        report = source_report()  # Given · When: 앱 코드(화면 코드)를 훑는다
        self.assertEqual(len(report["setting_reads"]), 1, f"설정 참조 {len(report['setting_reads'])}곳(1곳이어야 한다): {report['setting_reads']}")  # Then
        self.assertEqual(len(report["literals"]), 0, f"하드코딩 {len(report['literals'])}곳(0곳이어야 한다): {report['literals']}")
