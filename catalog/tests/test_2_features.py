"""문제 2 회원가 — 회귀 테스트(고치기 전후 모두 통과해야 한다).

맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
각 테스트 바로 위 주석은 그 테스트가 지키는 기능 이름(검증 기준 「지킬 기능」 표의 말) · 기능 ID · 테스트 ID다.
장바구니의 골드 단가는 지금 틀린 알려진 버그라 재현 테스트(test_2_problem.py)가 맡는다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import _text, screen_prices, set_tier


class MemberPriceFeatureTests(TestCase):
    # 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        category = make_category()  # Given: 정가 4,350원 상품 하나(정답 데이터셋 한 줄마다 화면 값을 비교한다)
        slug = make_product("호두 깜빠뉴", category, price=4350).slug
        # (등급, 확인할 화면과 그 화면에 보여야 할 글자) — 정답 데이터셋 한 줄 = subTest 한 행
        rows = [
            ("basic", {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원"}),
            ("gold", {"list": "3,910원", "detail": "3,910원"}),  # 같은 상품을 골드로 보면 회원가(4,350 × 90 ÷ 100 = 3,915 → 3,910)
        ]
        for tier, want in rows:
            with self.subTest(tier=tier):
                seen = screen_prices(self.client, slug, quantity=2, tier=tier)  # When: 그 등급으로 화면을 연다
                for screen, text in want.items():  # Then: 화면마다 보이는 금액
                    self.assertEqual(seen[screen], text, f"{tier} 등급 {screen} 화면: 「{text}」여야 하는데 「{seen[screen]}」로 보인다")

    # 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price(self):
        category = make_category()  # Given: 정답 데이터셋 한 줄마다 상품 하나(할인율 10%)
        # 정가 → 규칙으로 계산한 회원가: 4,350 × 90 ÷ 100 = 3,915 → 3,910 / 5,000 → 4,500 / 2,990 → 2,691 → 2,690 / 4,340 → 3,906 → 3,900
        for price, want in [(4350, "3,910원"), (5000, "4,500원"), (2990, "2,690원"), (4340, "3,900원")]:
            with self.subTest(price=price):
                slug = make_product(f"빵{price}", category, price=price).slug
                seen = screen_prices(self.client, slug, quantity=1, tier="gold")  # When: 골드 등급으로 화면을 연다
                self.assertEqual(seen["list"], want, f"정가 {price}원 목록: 「{want}」여야 하는데 「{seen['list']}」")  # Then: 목록 · 상세 · 주문
                self.assertEqual(seen["detail"], want, f"정가 {price}원 상세: 「{want}」여야 하는데 「{seen['detail']}」")
                self.assertEqual(seen["order_unit"], want, f"정가 {price}원 주문 단가: 「{want}」여야 하는데 「{seen['order_unit']}」")

    # 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_amount_and_total(self):
        category = make_category()  # Given: 정가 4,350원 상품 하나
        slug = make_product("호두 깜빠뉴", category, price=4350).slug
        # (등급, 수량, 줄 금액, 합계) — 일반: 4,350 × 2 = 8,700 / 골드: 3,910 × 2 = 7,820 · 3,910 × 3 = 11,730
        rows = [("basic", 2, "8,700원", "8,700원"), ("gold", 2, "7,820원", "7,820원"), ("gold", 3, "11,730원", "11,730원")]
        for tier, quantity, line, total in rows:
            with self.subTest(tier=tier, quantity=quantity):
                seen = screen_prices(self.client, slug, quantity=quantity, tier=tier)  # When: 담아서 주문한다
                self.assertEqual(seen["order_total"], total, f"{tier} {quantity}개 주문 금액: 「{total}」여야 하는데 「{seen['order_total']}」")  # Then
                if tier == "basic":  # 장바구니의 골드 단가는 알려진 버그라 재현 테스트가 맡는다
                    self.assertEqual(seen["cart_line"], line, f"{tier} {quantity}개 장바구니 줄 금액: 「{line}」여야 하는데 「{seen['cart_line']}」")
                    self.assertEqual(seen["cart_total"], total, f"{tier} {quantity}개 장바구니 합계: 「{total}」여야 하는데 「{seen['cart_total']}」")

    # 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_total_sums_lines(self):
        category = make_category()  # Given: 정가 4,350원 · 5,000원 상품 둘, 일반 등급
        bread = make_product("호두 깜빠뉴", category, price=4350).slug
        cake = make_product("우유 식빵", category, price=5000).slug
        set_tier(self.client, "basic")
        self.client.post(f"/cart/add/{bread}/", {"quantity": 2})  # When: 둘을 각각 2개 · 1개 담고 장바구니를 연다
        self.client.post(f"/cart/add/{cake}/", {"quantity": 1})
        html = self.client.get("/cart/").content.decode("utf-8")
        lines = {row["slug"]: row["line_total"] for row in read_rows(html.replace("<tr data-line=", "<tr data-product="))}
        self.assertEqual(lines.get(bread), "8,700원", f"4,350 × 2 = 8,700원이어야 하는데 「{lines.get(bread)}」")  # Then: 줄 금액 둘과 합계
        self.assertEqual(lines.get(cake), "5,000원", f"5,000 × 1 = 5,000원이어야 하는데 「{lines.get(cake)}」")
        self.assertEqual(_text(html, "cart-total"), "13,700원", f"8,700 + 5,000 = 13,700원이어야 하는데 「{_text(html, 'cart-total')}」")

    # 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_matches_rate(self):
        category = make_category()  # Given: 상품 하나, 골드 등급, 할인율 10%
        slug = make_product("호두 깜빠뉴", category, price=4350).slug
        set_tier(self.client, "gold")
        # 배너를 보여 주는 화면 — 한 줄 = subTest 한 행. 할인율 10%면 「골드 회원 10% 할인」
        for url in ["/products/", f"/products/{slug}/", "/cart/"]:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode("utf-8")  # When: 화면을 연다
                self.assertEqual(_text(html, "member-banner"), "골드 회원 10% 할인", f"{url} 배너: 「골드 회원 10% 할인」이어야 한다")  # Then
