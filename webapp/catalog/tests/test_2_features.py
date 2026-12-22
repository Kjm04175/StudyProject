"""문제 2 회귀 테스트: 고치기 전후 모두 통과해야 한다. 기대값은 업무 규칙(docs/rules-2.md)으로 계산했다."""

from django.test import TestCase, override_settings

from catalog.models import Order
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import screen_prices, set_tier

# 운영 설정이 바뀌어도(다음 달 15%) 회귀 테스트의 정답이 흔들리지 않게 할인율을 10%로 고정한다
RATES_10 = {"basic": 0, "gold": 10}


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class MemberPriceFeatureTest(TestCase):
    def setUp(self):
        bread = make_category("식빵·하드빵", "bread")
        for slug, name, price in [
            ("walnut-campagne", "호두 깜빠뉴", 4350),
            ("butter", "버터 식빵", 5000),
            ("salt", "소금빵", 2990),
            ("baguette", "바게트", 2995),
        ]:
            make_product(name, bread, price=price, slug=slug)

    # 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        for slug, price, total in [("walnut-campagne", "4,350원", "8,700원"), ("baguette", "2,995원", "5,990원")]:
            with self.subTest(slug=slug):  # Given: 끝자리 버림 대상이 될 수 있는 정가
                seen = screen_prices(self.client, slug, quantity=2, tier="basic")  # When
                self.assertEqual(  # Then
                    [seen[k] for k in ("list", "detail", "cart_unit", "cart_line", "cart_total", "order_unit", "order_total")],
                    [price, price, price, total, total, price, total],
                )

    # 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002
    def test_p1_gold_sees_discount_on_same_product(self):
        # Given: 호두 깜빠뉴 4,350원
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")  # When
        self.assertEqual([seen[k] for k in ("list", "detail", "order_unit")], ["3,910원"] * 3)  # Then (장바구니는 재현 C1)

    # 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-003
    def test_p1_basic_has_no_member_price_column(self):
        set_tier(self.client, "basic")  # Given
        listing = self.client.get("/products/")  # When
        detail = self.client.get("/products/walnut-campagne/")
        rows = read_rows(listing.content)
        self.assertEqual([r for r in rows if "member_price" in r], [])  # Then
        self.assertNotContains(listing, "회원가")
        self.assertNotContains(detail, 'id="member-price"')

    # 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10won(self):
        for slug, expected, total in [
            ("walnut-campagne", "3,910원", "7,820원"),  # 3,915 → 버림
            ("butter", "4,500원", "9,000원"),  # 버릴 끝자리 없음
            ("salt", "2,690원", "5,380원"),  # 2,691 → 버림
        ]:
            with self.subTest(slug=slug):  # Given
                seen = screen_prices(self.client, slug, quantity=2, tier="gold")  # When
                self.assertEqual(  # Then
                    [seen[k] for k in ("list", "detail", "order_unit", "order_total")],
                    [expected, expected, expected, total],
                )

    # 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_and_total_of_one_product(self):
        for tier, slug, quantity, amount in [("basic", "baguette", 3, "8,985원"), ("gold", "butter", 2, "9,000원")]:
            with self.subTest(tier=tier, slug=slug):  # Given
                seen = screen_prices(self.client, slug, quantity=quantity, tier=tier)  # When
                self.assertEqual(  # Then
                    [seen[k] for k in ("cart_line", "cart_total", "order_total")], [amount] * 3
                )

    # 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_total_adds_lines(self):
        set_tier(self.client, "basic")  # Given: 2,995원 3개 + 5,000원 1개
        self.client.post("/cart/add/baguette/", {"quantity": 3})
        self.client.post("/cart/add/butter/", {"quantity": 1})
        cart = self.client.get("/cart/")  # When
        order = self.client.post("/order/", follow=True)
        for page, total_id in [(cart, "cart-total"), (order, "order-total")]:  # Then
            with self.subTest(total_id=total_id):
                self.assertContains(page, '<td data-col="line_total" class="num">8,985원</td>', html=True)
                self.assertContains(page, '<td data-col="line_total" class="num">5,000원</td>', html=True)
                self.assertContains(page, f'<strong id="{total_id}">13,985원</strong>', html=True)

    # 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_on_every_screen(self):
        for tier, count in [("gold", 1), ("basic", 0)]:
            set_tier(self.client, tier)  # Given
            pages = {  # When
                "홈": self.client.get("/"),
                "목록": self.client.get("/products/"),
                "상세": self.client.get("/products/walnut-campagne/"),
                "예약": self.client.get("/reservations/new/"),
            }
            self.client.post("/cart/add/walnut-campagne/", {"quantity": 1})
            pages["장바구니"] = self.client.get("/cart/")
            pages["주문 완료"] = self.client.post("/order/", follow=True)
            for screen, page in pages.items():
                with self.subTest(tier=tier, screen=screen):  # Then
                    self.assertContains(page, "골드 회원 10% 할인", count=count)
                    self.assertContains(page, 'id="member-banner"', count=count)

    # 모든 화면의 머리글에 고른 회원 등급과 장바구니에 담은 수가 보이고, 장바구니 제목에 등급이 보인다 (N1) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_n1_header_tier_and_cart_count(self):
        for tier, label in [("basic", "일반"), ("gold", "골드")]:
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # Given: 2개 + 3개
                self.client.post("/cart/clear/")
                self.client.post("/cart/add/walnut-campagne/", {"quantity": 2})
                self.client.post("/cart/add/butter/", {"quantity": 3})
                cart = self.client.get("/cart/")  # When
                pages = [self.client.get(url) for url in ("/", "/products/", "/products/butter/", "/reservations/new/")]
                for page in [cart, *pages]:  # Then
                    self.assertContains(page, f'<option value="{tier}" selected>{label}</option>', html=True)
                    self.assertContains(page, '<a href="/cart/" id="nav-cart">장바구니 (5)</a>', html=True)
                self.assertContains(cart, f'<span class="muted">({label} 회원)</span>', html=True)

    # 모든 화면의 머리글에 고른 회원 등급과 장바구니에 담은 수가 보이고, 장바구니 제목에 등급이 보인다 (N1) · F-COMMON-001 · T-COMMON-001-FUNC-002
    def test_n1_first_visit_is_basic_with_empty_cart(self):
        # Given: 등급을 고르지 않고 담은 것도 없다
        page = self.client.get("/cart/")  # When
        self.assertContains(page, '<option value="basic" selected>일반</option>', html=True)  # Then
        self.assertContains(page, '<a href="/cart/" id="nav-cart">장바구니 (0)</a>', html=True)
        self.assertContains(page, '<span class="muted">(일반 회원)</span>', html=True)

    # 상품 상세에는 재료, 영업 중인 매장의 재고, 숨기지 않은 리뷰와 별점이 보인다 (N2) · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_n2_detail_ingredients_stock_reviews(self):
        category = make_category("케이크", "cake")  # Given
        make_product(
            "호두 파운드", category, slug="pound", ingredients=["호두", "버터", "밀가루"],
            stocks=[(make_store("본점"), 3), (make_store("수원점", is_open=False), 10)],
            reviews=[4, 5, (1, True)],
        )
        make_product("빈 상품", category, slug="empty")
        for tier in ("basic", "gold"):
            with self.subTest(tier=tier):
                set_tier(self.client, tier)
                full = self.client.get("/products/pound/")  # When
                empty = self.client.get("/products/empty/")
                self.assertContains(full, "<p>재료: 밀가루, 버터, 호두</p>", html=True)  # Then
                self.assertContains(full, "<p>본점: 3개</p>", html=True)
                self.assertNotContains(full, "수원점")
                self.assertContains(full, '<span class="muted">4.5 (2)</span>', html=True)
                self.assertContains(full, "<p>★5</p>", html=True)
                self.assertContains(full, "<p>★4</p>", html=True)
                self.assertNotContains(full, "★1")
                self.assertContains(empty, '<span class="muted">등록된 재료 없음</span>', html=True)
                self.assertContains(empty, '<p class="soldout">품절</p>', html=True)
                self.assertContains(empty, '<p class="muted">리뷰 없음</p>', html=True)

    # 주문하면 장바구니가 비워진다 (N3) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_n3_order_empties_cart(self):
        for number, tier in enumerate(("basic", "gold"), 1):
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # Given
                self.client.post("/cart/add/walnut-campagne/", {"quantity": 2})
                self.client.post("/order/")  # When
                cart = self.client.get("/cart/")
                self.assertEqual(Order.objects.count(), number)  # Then
                self.assertContains(cart, "장바구니가 비어 있습니다.")
                self.assertContains(cart, '<a href="/cart/" id="nav-cart">장바구니 (0)</a>', html=True)
