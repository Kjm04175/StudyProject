"""문제 1 재현 테스트: 고치기 전에는 실패가 정상이고, 고친 뒤에는 통과해야 한다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store


class ProductListQueryCountTest(TestCase):
    def query_count(self):
        with CaptureQueriesContext(connection) as context:
            self.assertEqual(self.client.get("/products/").status_code, 200)
        return len(context.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다 (G1) · F-CATALOG-008 · T-CATALOG-008-REG-001
    def test_g1_query_count_does_not_grow(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        few = self.query_count()
        make_products(20, category, stores)
        many = self.query_count()
        message = f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가)"
        self.assertEqual(few, many, message)
        self.assertLessEqual(many, 8, message)
