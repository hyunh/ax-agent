"""문제 1 상품 목록 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과)."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.models import Store
from catalog.tests.factories import make_products


def count_queries(client, url="/products/"):
    with CaptureQueriesContext(connection) as queries:
        response = client.get(url)
    assert response.status_code == 200
    return len(queries)


class ProductListQueryCountTests(TestCase):
    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow(self):
        first = make_products(5)
        few = count_queries(self.client)
        make_products(20, category=first[0].category, stores=list(Store.objects.all()))
        many = count_queries(self.client)
        self.assertEqual(
            many - few, 0,
            f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가)",
        )
        self.assertLessEqual(many, 8, f"상품 25개 → 쿼리 {many}개(8개 이하여야 한다)")
