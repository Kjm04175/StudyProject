"""ID 검사: 픽업 예약 · 공통 영역."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecks


class PickupCommonIdTest(IdChecks, SimpleTestCase):
    DOMAINS = ("PICKUP", "COMMON")
