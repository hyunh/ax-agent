"""문제 1 상품 목록 — 회귀 테스트(고치기 전후 모두 통과해야 한다).

맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
각 테스트 바로 위 주석은 그 테스트가 지키는 기능 이름(검증 기준 「지킬 기능」 표의 말)이다.
"""

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


class ProductListFeatureTests(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        cake = make_category("케이크", "cake")
        for i in range(1, 6):
            make_product(f"판매 상품 {i}", cake)
        make_product("판매 중지 상품", cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → 5줄이어야 하는데 {len(rows)}줄로 보인다")
        self.assertNotIn("판매 중지 상품", names(rows), "판매 중지 상품이 목록에 보인다")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        # 식빵(2)을 먼저, 케이크(1)를 나중에 만들고 이름도 순서와 다르게 넣는다
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(
            names(list_rows(self.client)),
            ["녹차 롤", "호두 롤", "우유 식빵"],
            "케이크(1) 녹차 롤 · 호두 롤, 식빵(2) 우유 식빵 순서여야 한다",
        )

    # 주요 재료는 가나다순으로 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_all_shown(self):
        cake = make_category("케이크", "cake")
        make_product("재료 셋", cake, ingredients=["호두", "밀가루", "버터"])
        row = by_name(list_rows(self.client))["재료 셋"]
        self.assertEqual(row["ingredients"], "밀가루, 버터, 호두", f"재료 3개 → 3개 모두 보여야 한다(「외 0개」가 붙으면 안 된다): 「{row['ingredients']}」")

    # 주요 재료는 가나다순으로 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_collapsed(self):
        cake = make_category("케이크", "cake")
        make_product("재료 넷", cake, ingredients=["호두", "밀가루", "버터", "설탕"])
        row = by_name(list_rows(self.client))["재료 넷"]
        self.assertEqual(row["ingredients"], "밀가루, 버터, 설탕 외 1개", f"재료 4개 → 3개 + 「외 1개」여야 한다: 「{row['ingredients']}」")

    # 주요 재료는 가나다순으로 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_sorted_by_name(self):
        cake = make_category("케이크", "cake")
        # 이름순과 다르게 넣는다(호두, 버터, 밀가루, 설탕, 달걀)
        make_product("재료 다섯", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        row = by_name(list_rows(self.client))["재료 다섯"]
        self.assertEqual(row["ingredients"], "달걀, 밀가루, 버터 외 2개", f"재료 5개 → 가나다순 3개 + 「외 2개」여야 한다: 「{row['ingredients']}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_stores_only_sum(self):
        cake = make_category("케이크", "cake")
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        # 리뷰도 여러 개 둔다(재고와 리뷰를 한 쿼리에서 묶어 합이 부풀려지는 실수를 잡는다)
        make_product(
            "재고 합산", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5, 3]
        )
        row = by_name(list_rows(self.client))["재고 합산"]
        self.assertEqual(row["stock"], "7개", f"영업 3개 + 4개, 휴업 10개 → 「7개」여야 한다: 「{row['stock']}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_soldout_boundary(self):
        cake = make_category("케이크", "cake")
        main, closed = make_store("본점"), make_store("수원점", is_open=False)
        make_product("휴업에만 재고", cake, stocks=[(main, 0), (closed, 5)])
        make_product("재고 1개", cake, stocks=[(main, 1), (closed, 5)])
        make_product("재고 행 없음", cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["휴업에만 재고"]["stock"], "품절", f"영업 매장 0개 + 휴업 5개 → 「품절」이어야 한다: 「{rows['휴업에만 재고']['stock']}」")
        self.assertEqual(rows["재고 1개"]["stock"], "1개", f"영업 매장 1개(휴업 5개) → 「1개」여야 한다: 「{rows['재고 1개']['stock']}」")
        self.assertEqual(rows["재고 행 없음"]["stock"], "품절", f"재고 기록이 없으면 「품절」이어야 한다: 「{rows['재고 행 없음']['stock']}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_hidden_excluded_and_rounded(self):
        cake = make_category("케이크", "cake")
        # 보이는 4 · 4 · 5 · 4 + 숨김 1 → 17 ÷ 4 = 4.25 → 4.3 (학교 반올림. 파이썬 round는 4.2)
        make_product("별점 평균", cake, reviews=[4, 4, 5, 4, (1, True)])
        row = by_name(list_rows(self.client))["별점 평균"]
        self.assertEqual(row["rating"], "4.3 (4)", f"보이는 리뷰 4 · 4 · 5 · 4점(숨김 1점 제외) → 「4.3 (4)」여야 한다: 「{row['rating']}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_visible_reviews(self):
        cake = make_category("케이크", "cake")
        make_product("리뷰 없음 상품", cake)
        make_product("숨김만 있는 상품", cake, reviews=[(1, True), (2, True)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["리뷰 없음 상품"]["rating"], "리뷰 없음", f"리뷰 0개 → 「리뷰 없음」이어야 한다: 「{rows['리뷰 없음 상품']['rating']}」")
        self.assertEqual(rows["숨김만 있는 상품"]["rating"], "리뷰 없음", f"보이는 리뷰 0개(숨김 2개) → 「리뷰 없음」이어야 한다: 「{rows['숨김만 있는 상품']['rating']}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review_and_below_half(self):
        cake = make_category("케이크", "cake")
        make_product("리뷰 한 개", cake, reviews=[5])
        # 4 · 4 · 4 · 4 · 5 → 21 ÷ 5 = 4.2 (올림 경계 아래: 4.3이 되면 안 된다)
        make_product("평균 4.2", cake, reviews=[4, 4, 4, 4, 5])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["리뷰 한 개"]["rating"], "5.0 (1)", f"리뷰 1개(5점) → 「5.0 (1)」이어야 한다: 「{rows['리뷰 한 개']['rating']}」")
        self.assertEqual(rows["평균 4.2"]["rating"], "4.2 (5)", f"4 · 4 · 4 · 4 · 5점 → 「4.2 (5)」여야 한다: 「{rows['평균 4.2']['rating']}」")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake")
        product = make_product("링크 상품", cake, slug="cake-001")
        row = by_name(list_rows(self.client))["링크 상품"]
        self.assertEqual(row["href"], "/products/cake-001/", f"slug cake-001 → 링크가 /products/cake-001/여야 한다: 「{row['href']}」")
        detail = self.client.get(row["href"])
        self.assertContains(detail, product.name, msg_prefix="링크를 따라간 상세 화면에 상품명이 없다")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_visible_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("재고 변경", cake, stocks=[(main, 3), (gangnam, 4)])
        before = by_name(list_rows(self.client))["재고 변경"]["stock"]
        self.assertEqual(before, "7개", f"본점 3개 + 강남점 4개 → 「7개」여야 한다: 「{before}」")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        after = by_name(list_rows(self.client))["재고 변경"]["stock"]
        self.assertEqual(after, "12개", f"본점 3개 → 8개로 바꾼 뒤 새로 고침 → 「12개」(8 + 4)여야 한다: 「{after}」")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_visible_next_request(self):
        cake = make_category("케이크", "cake")
        product = make_product("리뷰 변경", cake, reviews=[4])
        before = by_name(list_rows(self.client))["리뷰 변경"]["rating"]
        self.assertEqual(before, "4.0 (1)", f"리뷰 4점 1개 → 「4.0 (1)」여야 한다: 「{before}」")
        Review.objects.create(product=product, rating=5)
        after = by_name(list_rows(self.client))["리뷰 변경"]["rating"]
        self.assertEqual(after, "4.5 (2)", f"리뷰 5점을 더한 뒤 새로 고침 → 「4.5 (2)」여야 한다: 「{after}」")
        Review.objects.filter(product=product, rating=5).update(is_hidden=True)
        hidden = by_name(list_rows(self.client))["리뷰 변경"]["rating"]
        self.assertEqual(hidden, "4.0 (1)", f"5점 리뷰를 숨긴 뒤 새로 고침 → 「4.0 (1)」여야 한다: 「{hidden}」")

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake")
        many = make_product("상세 별점 평균", cake, reviews=[4, 4, 5, 4, (1, True)])
        single = make_product("상세 별점 하나", cake, reviews=[5])
        rows = by_name(list_rows(self.client))
        for product, expected in ((many, "4.3 (4)"), (single, "5.0 (1)")):
            with self.subTest(product=product.name):
                self.assertEqual(rows[product.name]["rating"], expected, f"목록 별점이 「{expected}」여야 한다: 「{rows[product.name]['rating']}」")
                detail = self.client.get(f"/products/{product.slug}/")
                self.assertContains(detail, expected, msg_prefix=f"상세 화면 별점이 목록과 같은 「{expected}」여야 한다")
