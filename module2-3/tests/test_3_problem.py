"""문제 3 재현 테스트: 고치기 전에는 실패가 정상, 고친 뒤 통과. 기대값은 업무 규칙(docs/rules-3.md)으로 정했다.

공통 조건: 본점 08:00~20:00, 월요일 휴무, 상품 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00 서울 시각.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."
NOTHING = {"reservations": 0, "notifications": 0}


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        make_product("호두 깜빠뉴", make_category("식빵", "bread"), price=4350, slug=SLUG)
        clock = frozen_now(NOW)
        clock.__enter__()
        self.addCleanup(clock.__exit__, None, None, None)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday(self):
        other = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=2)  # 수요일 휴무
        cases = [
            (self.store, "2026-12-07", MSG_CLOSED),  # 월요일
            (self.store, "2026-12-06", None),  # 일요일
            (other, "2026-12-02", "선택한 날(수요일)은 강남점 휴무일입니다."),
            (other, "2026-12-03", None),  # 목요일
        ]
        for store, day, message in cases:  # Given: 매장의 휴무 요일
            with self.subTest(store=store.name, day=day):
                Reservation.objects.all().delete()
                result = reserve(self.client, store, SLUG, 2, day, "11:00")  # When
                if message is None:  # Then
                    self.assertTrue(result["ok"], result)
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], message)
                    self.assertEqual(saved_counts(), NOTHING)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_closed_day_message_comes_before_hours(self):
        # Given: 월요일 마감 뒤(휴무와 영업시간을 함께 어긴다)
        result = reserve(self.client, self.store, SLUG, 2, "2026-12-07", "19:45")  # When
        self.assertEqual(result["message"], MSG_CLOSED)  # Then: 휴무 안내가 먼저다
        self.assertEqual(saved_counts(), NOTHING)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        DailyCapacity.objects.create(store=self.store, product=product(SLUG), daily_limit=12)
        cases = [
            ("11:00", "12:00", 3, MSG_OVER_2),
            ("11:00", "12:00", 2, None),
            ("08:00", "12:00", 3, MSG_OVER_2),  # 서울 08:00은 UTC로 전날이지만 같은 날이다
        ]
        for prior_time, time, quantity, message in cases:
            with self.subTest(prior_time=prior_time, quantity=quantity):
                Reservation.objects.all().delete()
                self.assertTrue(reserve(self.client, self.store, SLUG, 10, "2026-12-02", prior_time)["ok"])  # Given: 10개
                before = saved_counts()
                result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", time)  # When
                if message is None:  # Then
                    self.assertTrue(result["ok"], result)
                    self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 2})
                else:
                    self.assertEqual(result["message"], message)
                    self.assertEqual(saved_counts(), before)
