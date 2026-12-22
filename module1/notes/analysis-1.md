# 문제 1 원인 분석

코드는 고치지 않았다. 해결책은 아직 실행해 확인하지 않았다.

## 코드 흐름

`/products/` → `catalog/urls.py:9` → `catalog/views.py:27` `product_list` → `templates/catalog/product_list.html:17` 반복문 → `catalog/models.py`의 속성

## 원인 후보를 잰 숫자로 거르기

| 후보 | 판단 | 근거 |
|---|---|---|
| 상품마다 따로 조회한다(N+1) | 원인 | 아래 계산이 측정값 3개와 같고, 쿼리 패턴의 반복 횟수(별점 40, 나머지 20)와도 같다 |
| 페이지를 나누지 않아 행이 많다 | 제외 | 행 수만으로는 쿼리 수가 늘지 않는다. 제약 1로 바꿀 수도 없다 |
| 종류 필터의 상품 수 계산 | 제외 | `catalog/views.py:9` 쿼리 1번으로 고정이다 |

상품 1개당 쿼리 5번:

| 횟수 | 조회 | 위치 |
|---|---|---|
| 1 | 종류 | `templates/catalog/product_list.html:20` |
| 1 | 재료 | `catalog/models.py:54` |
| 1 | 영업 매장 재고 합계 | `catalog/models.py:62` |
| 2 | 별점 | `catalog/models.py:68`, 템플릿 27행에서 두 번 호출 |

고정 쿼리는 상품 목록 1번, 종류 필터 1번, 종류를 골랐을 때 선택 종류 1번이다.
케이크 3 + 20×5 = 103, 식빵·하드빵 3 + 120×5 = 603, 전체 2 + 600×5 = 3,002.

## 방법 비교

| 방법 | 바꾸는 파일 | 장단점 |
|---|---|---|
| A. 뷰에서 미리 조회하고, 모델 속성은 미리 구한 값이 있으면 쓴다 | `catalog/views.py` · `catalog/models.py` | 반올림(R5)과 재료 줄임(R3) 규칙이 모델 한 곳에 남는다. 템플릿은 그대로다. 상세 화면이 쓰는 코드를 건드린다 |
| B. 모델은 두고, 뷰에서 화면에 쓸 값을 만들어 템플릿에 넘긴다 | `catalog/views.py` · `templates/catalog/product_list.html` | 상세 화면은 영향이 없다. R3 · R5 규칙이 두 곳에 복사된다 |

파일 수는 둘 다 2개다. 규칙이 복사되지 않는 **A를 추천한다**.

## A의 내용

- 종류는 `select_related("category")`, 재료는 `prefetch_related("ingredients")`로 가져온다.
- 재고 합계, 별점 합계, 리뷰 수는 `Subquery`로 `annotate`한다. `stocks`와 `reviews`를 한 번에 JOIN하면 합계가 부푼다.
- 속성은 미리 구한 값이 없으면 지금처럼 조회한다. 재료 정렬은 파이썬에서 한다.
- 별점 반올림은 지금의 `Decimal` `ROUND_HALF_UP`을 유지한다.
- 저장(캐시)과 페이지 나누기는 하지 않는다(제약 1 · 2).

## 쓰는 곳(검색 결과)

| 코드 | 쓰는 곳 |
|---|---|
| `ingredient_names` | `templates/catalog/product_list.html:23` |
| `stock_total` | `templates/catalog/product_list.html:24` |
| `rating_summary` | `templates/catalog/product_list.html:27`, `templates/catalog/product_detail.html:21` |
| `product_list` | `catalog/urls.py:9` |
