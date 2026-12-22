"""ID 검사: 상품 목록 · 회원가 영역."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecks


class CatalogPricingIdTest(IdChecks, SimpleTestCase):
    DOMAINS = ("CATALOG", "PRICING")
