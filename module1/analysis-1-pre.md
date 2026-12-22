# 문제 1 선분석 (2단계 전 초안)

코드를 읽고 쓴 초안이다. 코드는 고치지 않았고 해결책을 실행해 보지 않았다. `CONTRACT-1.md`의 「원인 분석 추천안」은 비워 두었다.

## 원인

상품 1개마다 쿼리 5번이 실행된다(N+1 쿼리).

| 상품당 횟수 | 무엇 | 근거 |
|---|---|---|
| 1 | 종류 이름 | `templates/catalog/product_list.html:20` `product.category.name` |
| 1 | 재료 | `catalog/models.py:54` `ingredients.order_by("name")` |
| 1 | 재고 합계 | `catalog/models.py:62` `stocks.filter(...).aggregate` |
| 2 | 별점 | `catalog/models.py:68`. 템플릿 27행이 `rating_summary`를 두 번 부른다 |

전체 3,002개 = 600 × 5 + 2(상품 목록, 종류 필터). 종류를 고르면 선택한 종류 조회 1개가 더 붙는다(103 = 20 × 5 + 3).

## 추천 방법

1. `catalog/views.py`의 `product_list`에서 `select_related("category")`와 `prefetch_related("ingredients")`를 쓴다.
2. 재고 합계, 별점 합계, 리뷰 수는 상관 서브쿼리(`Subquery`)로 `annotate`한다.
3. `catalog/models.py`의 속성은 미리 계산한 값이 있으면 그것을 쓰고, 없으면 지금처럼 조회한다.
4. 재료는 `self.ingredients.all()`을 받아 파이썬에서 정렬한다.

상품 수와 무관하게 쿼리 3~4개가 될 것으로 추측한다(G1 조건은 8개 이하).

## 범위

- **수정 파일:** `catalog/views.py` · `catalog/models.py`
- **건드리지 않을 파일:** `catalog/shop_views.py`, `catalog/templatetags/`, `catalog/seeding.py`, `docs/`, `harness/*.py`
- **함께 영향받는 화면:** 상품 상세의 별점(`templates/catalog/product_detail.html:21`이 `rating_summary`를 쓴다)

## 함정

| 하면 안 되는 것 | 깨지는 것 |
|---|---|
| `stocks`와 `reviews`를 한 번에 JOIN해서 `Sum` | 행이 곱해져 재고와 별점 값이 틀린다 (R4, R5) |
| DB의 `Avg`/`Round`나 파이썬 `round()`로 별점 반올림 | 4.25가 4.3이 아닐 수 있다 (R5) |
| 영업 매장, 숨김 리뷰 조건 누락 | R4, R5 |
| 재고 합계가 없을 때 `None` 그대로 표시 | 「품절」 조건 확인 필요 (R4) |
| 캐시, 페이지 나누기 | 제약 1 · 2, R7 |

## 테스트로 지킬 것

R1~R7, G1, 그리고 상품 상세의 별점.
