"""문제 3 회귀 테스트: 고치기 전후 모두 통과해야 한다. 기대값은 업무 규칙(docs/rules-3.md)으로 정했다.

공통 조건: 본점 08:00~20:00, 월요일 휴무, 상품 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00 서울 시각.
픽업 날짜는 화~토요일로 잡는다(휴무 요일 판단은 재현 테스트 C1이 맡는다).
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_RANGE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."
NOTHING = {"reservations": 0, "notifications": 0}


def status_rows(html):
    """「예약 현황」 표의 행을 {data-col: 화면 글자} 목록으로 읽는다."""
    table = re.search(r'id="reservation-status">(.*?)</table>', html.decode("utf-8"), flags=re.S).group(1)
    rows = []
    for row in re.findall(r"<tr>(.*?)</tr>", table, flags=re.S):
        cells = re.findall(r'data-col="(\w+)">(.*?)</td>', row, flags=re.S)
        if cells:
            rows.append({col: re.sub(r"<[^>]+>", "", text).strip() for col, text in cells})
    return rows


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        make_product("호두 깜빠뉴", make_category("식빵", "bread"), price=4350, slug=SLUG)
        clock = frozen_now(NOW)
        clock.__enter__()
        self.addCleanup(clock.__exit__, None, None, None)

    def reserve(self, day, time, quantity=2):
        return reserve(self.client, self.store, SLUG, quantity, day, time)

    def assert_accepted(self, result):
        self.assertTrue(result["ok"], result)
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    def assert_rejected(self, result, message):
        self.assertEqual(result["message"], message)
        self.assertEqual(saved_counts(), NOTHING)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_saves_reservation_and_notification(self):
        # Given: 예약이 없다
        # When
        result = self.reserve("2026-12-02", "11:00", 2)
        # Then
        self.assertEqual(result["message"], "예약 완료: 확인 번호 P00001")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_business_hours_and_last_pickup(self):
        cases = [("19:30", None), ("19:31", MSG_HOURS), ("19:45", MSG_HOURS), ("08:00", None), ("07:59", MSG_HOURS)]
        for time, message in cases:  # Given: 수요일 픽업 시각
            with self.subTest(time=time):
                Reservation.objects.all().delete()
                result = self.reserve("2026-12-02", time)  # When
                if message is None:  # Then
                    self.assert_accepted(result)
                else:
                    self.assert_rejected(result, message)

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_lead_time(self):
        cases = [("16:00", None), ("15:59", MSG_LEAD), ("15:30", MSG_LEAD)]
        for time, message in cases:  # Given: 오늘 픽업 시각
            with self.subTest(time=time):
                Reservation.objects.all().delete()
                result = self.reserve("2026-12-01", time)  # When
                if message is None:  # Then
                    self.assert_accepted(result)
                else:
                    self.assert_rejected(result, message)

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_within_seven_days(self):
        cases = [("2026-12-08", None), ("2026-12-09", MSG_RANGE), ("2026-11-30", MSG_RANGE)]
        for day, message in cases:  # Given: 7일째 · 8일째 · 어제
            with self.subTest(day=day):
                Reservation.objects.all().delete()
                result = self.reserve(day, "11:00")  # When
                if message is None:  # Then
                    self.assert_accepted(result)
                else:
                    self.assert_rejected(result, message)

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_range(self):
        cases = [(1, None), (10, None), (0, MSG_QUANTITY), (11, MSG_QUANTITY)]
        for quantity, message in cases:  # Given: 수량
            with self.subTest(quantity=quantity):
                Reservation.objects.all().delete()
                result = self.reserve("2026-12-02", "11:00", quantity)  # When
                if message is None:  # Then
                    self.assert_accepted(result)
                else:
                    self.assert_rejected(result, message)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_daily_limit_at_same_time(self):
        DailyCapacity.objects.create(store=self.store, product=product(SLUG), daily_limit=12)
        cases = [
            ("2026-12-02", "2026-12-02", 2, None),
            ("2026-12-02", "2026-12-02", 3, MSG_OVER_2),
            ("2026-12-03", "2026-12-02", 10, None),  # 다른 날의 예약은 세지 않는다
        ]
        for prior_day, day, quantity, message in cases:
            with self.subTest(prior_day=prior_day, quantity=quantity):
                Reservation.objects.all().delete()
                self.assertTrue(self.reserve(prior_day, "11:00", 10)["ok"])  # Given: 11:00에 10개
                before = saved_counts()
                result = self.reserve(day, "11:00", quantity)  # When
                if message is None:  # Then
                    self.assertTrue(result["ok"], result)
                    self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 2})
                else:
                    self.assertEqual(result["message"], message)
                    self.assertEqual(saved_counts(), before)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_shows_highest_priority_message_only(self):
        cases = [
            ("2026-12-09", "11:00", 11, MSG_QUANTITY),  # 수량 + 8일째
            ("2026-12-09", "19:45", 2, MSG_RANGE),  # 8일째 + 마감 뒤
            ("2026-12-01", "07:00", 2, MSG_HOURS),  # 영업 전 + 2시간 안 됨
        ]
        for day, time, quantity, message in cases:  # Given: 두 규칙을 함께 어기는 입력
            with self.subTest(day=day, time=time, quantity=quantity):
                response = self.client.post(  # When
                    "/reservations/new/",
                    {"store": self.store.pk, "product": SLUG, "quantity": quantity, "pickup_date": day, "pickup_time": time},
                )
                shown = re.findall(r'class="message[^"]*"[^>]*>(.*?)</p>', response.content.decode("utf-8"), flags=re.S)
                self.assertEqual([text.strip() for text in shown], [message])  # Then: 안내 하나
                self.assertEqual(saved_counts(), NOTHING)

    # 기능: 「예약 현황」 표는 픽업 날짜 · 매장 · 상품별 예약 합계와 하루 한도를 보이고, 한도를 넘으면 「한도 초과」로 표시한다 (ST) · F-COMMON-002 · T-COMMON-002-FUNC-001
    def test_st_status_total_and_over_limit(self):
        DailyCapacity.objects.create(store=self.store, product=product(SLUG), daily_limit=12)
        # Given: 저장된 예약(고치기 전에 들어온 것처럼 직접 넣는다). 12-02는 10 + 2, 12-03은 10 + 3
        for pickup, quantity in [("2026-12-02 11:00", 10), ("2026-12-02 12:00", 2), ("2026-12-03 11:00", 10), ("2026-12-03 12:00", 3)]:
            Reservation.objects.create(store=self.store, product=product(SLUG), quantity=quantity, pickup_at=at(pickup), created_at=at(NOW))
        # When
        rows = status_rows(self.client.get("/reservations/new/").content)
        # Then
        common = {"store": "본점 (08:00~20:00, 월요일 휴무)", "product": "호두 깜빠뉴", "limit": "12개"}
        self.assertEqual(
            rows,
            [
                {"date": "12-02(수)", "total": "12개", "state": "정상", **common},
                {"date": "12-03(목)", "total": "13개", "state": "한도 초과", **common},
            ],
        )

    # 기능: 「예약 현황」 표는 픽업 날짜 · 매장 · 상품별 예약 합계와 하루 한도를 보이고, 한도를 넘으면 「한도 초과」로 표시한다 (ST) · F-COMMON-002 · T-COMMON-002-FUNC-002
    def test_st_done_page_adds_new_reservation(self):
        DailyCapacity.objects.create(store=self.store, product=product(SLUG), daily_limit=12)
        self.assertTrue(self.reserve("2026-12-02", "11:00", 10)["ok"])  # Given: 11:00에 10개
        # When: 12:00에 2개를 예약한다
        response = self.client.post(
            "/reservations/new/",
            {"store": self.store.pk, "product": SLUG, "quantity": 2, "pickup_date": "2026-12-02", "pickup_time": "12:00"},
        )
        # Then: 완료 화면의 표에 합계가 늘어 있다
        rows = status_rows(response.content)
        self.assertEqual([(r["date"], r["total"], r["limit"], r["state"]) for r in rows], [("12-02(수)", "12개", "12개", "정상")])
