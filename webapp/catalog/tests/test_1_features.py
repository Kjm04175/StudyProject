"""문제 1 회귀 테스트: 고치기 전후 모두 통과해야 한다. 기대값은 업무 규칙(docs/rules-1.md)으로 계산했다."""

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows


class ProductListFeatureTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)
        self.bread = make_category("식빵", "bread", display_order=2)
        self.store_a = make_store("본점")
        self.store_b = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    def rows(self, url="/products/"):
        return by_name(read_rows(self.client.get(url).content))

    # 판매 중인 상품만 목록에 보인다 (R1) · F-CATALOG-001 · T-CATALOG-001-FUNC-001
    def test_r1_only_active_products(self):
        for i in range(5):
            make_product(f"판매 {i}", self.cake)
        make_product("중지 상품", self.cake, is_active=False)
        self.assertEqual(sorted(self.rows()), [f"판매 {i}" for i in range(5)])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2) · F-CATALOG-002 · T-CATALOG-002-FUNC-001
    def test_r2_order_by_category_then_name(self):
        make_product("우유 식빵", self.bread)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        rows = read_rows(self.client.get("/products/").content)
        self.assertEqual(names(rows), ["녹차 롤", "호두 롤", "우유 식빵"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2) · F-CATALOG-002 · T-CATALOG-002-FUNC-002
    def test_r2_category_filter_and_column(self):
        make_product("우유 식빵", self.bread)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        rows = read_rows(self.client.get("/products/?category=cake").content)
        self.assertEqual([(r["name"], r["category"]) for r in rows], [("녹차 롤", "케이크"), ("호두 롤", "케이크")])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-001
    def test_r3_ingredients_limit_and_order(self):
        make_product("셋", self.cake, ingredients=["호두", "버터", "밀가루"])
        make_product("넷", self.cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        make_product("다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        rows = self.rows()
        self.assertEqual(rows["셋"]["ingredients"], "밀가루, 버터, 호두")
        self.assertEqual(rows["넷"]["ingredients"], "밀가루, 버터, 설탕 외 1개")
        self.assertEqual(rows["다섯"]["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001
    def test_r4_stock_of_open_stores(self):
        # 리뷰를 함께 넣는다: 재고와 리뷰를 한 번에 JOIN해 합계가 부푸는 실수를 잡는다
        make_product("합산", self.cake, stocks=[(self.store_a, 3), (self.store_b, 4), (self.closed, 10)], reviews=[4, 5])
        make_product("휴업만", self.cake, stocks=[(self.closed, 5)])
        make_product("영", self.cake, stocks=[(self.store_a, 0)])
        make_product("하나", self.cake, stocks=[(self.store_a, 1)])
        rows = self.rows()
        self.assertEqual(
            [rows[n]["stock"] for n in ("합산", "휴업만", "영", "하나")], ["7개", "품절", "품절", "1개"]
        )

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-001
    def test_r5_rating_summary(self):
        # 4 + 4 + 5 + 4 = 17, 17 / 4 = 4.25 → 4.3
        make_product("반올림", self.cake, reviews=[4, 4, 5, 4, (1, True)],
                     stocks=[(self.store_a, 1), (self.store_b, 1)])
        make_product("없음", self.cake)
        make_product("숨김만", self.cake, reviews=[(5, True)])
        make_product("하나", self.cake, reviews=[5])
        rows = self.rows()
        self.assertEqual(
            [rows[n]["rating"] for n in ("반올림", "없음", "숨김만", "하나")],
            ["4.3 (4)", "리뷰 없음", "리뷰 없음", "5.0 (1)"],
        )

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-002
    def test_r5_detail_rating(self):
        make_product("상세", self.cake, slug="detail", reviews=[4, 4, 5, 4, (1, True)])
        response = self.client.get("/products/detail/")
        self.assertContains(response, '<span class="muted">4.3 (4)</span>', html=True)

    # 상품명을 누르면 그 상품의 상세 화면으로 간다 (R6) · F-CATALOG-006 · T-CATALOG-006-FUNC-001
    def test_r6_name_links_to_detail(self):
        make_product("링크", self.cake, slug="cake-001")
        href = self.rows()["링크"]["href"]
        self.assertEqual(href, "/products/cake-001/")
        self.assertEqual(self.client.get(href).status_code, 200)

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) · F-CATALOG-007 · T-CATALOG-007-FUNC-001
    def test_r7_changes_visible_on_next_request(self):
        product = make_product("변경", self.cake, stocks=[(self.store_a, 3), (self.store_b, 4)], reviews=[5])
        before = self.rows()["변경"]
        self.assertEqual((before["stock"], before["rating"]), ("7개", "5.0 (1)"))
        Stock.objects.filter(product=product, store=self.store_a).update(quantity=8)
        Review.objects.create(product=product, rating=3)
        after = self.rows()["변경"]
        self.assertEqual((after["stock"], after["rating"]), ("12개", "4.0 (2)"))
