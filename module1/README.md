# module1 — 문제 1 「상품 목록이 점점 느려진다」 진행 산출물

진행 범위: 기본 하네스 구축부터 5단계 전후 비교까지(문제 1 교안 전체). 뮤테이션 7개 중 7개를 잡았고, 실습 앱에 `baseline-1` 태그(커밋 `74b12f7`)를 달았다. 코드를 고쳤고 리뷰의 필수 수정은 없다. 수정은 실습 앱에 커밋했다(`f1e5110` 「문제 1 수정」). 커밋한 코드로 다시 측정하고 실제 서버에서 확인했다(`notes/review-1.md`).

## 파일

| 파일 | 내용 | 실습 앱(`module/app`)에서의 위치 |
|---|---|---|
| `analysis-1-pre.md` | 2단계 전에 쓴 선분석 초안(정식 분석은 `notes/analysis-1.md`) | 없음(참고용) |
| `claude/settings.local.json` | 폴더별 권한 규칙 | `.claude/settings.local.json` |
| `notes/problems.md` | 요청 1을 문제로 정리한 메모 | `notes/problems.md` |
| `harness/CONTRACT-1.md` | 검증 기준. 「재현」 표, 원인 분석 추천안, 영향 범위, 지킬 기능 · 재현 테스트 · 비교표를 채움 | `harness/CONTRACT-1.md` |
| `notes/analysis-1.md` | 원인 분석 결과 | `notes/analysis-1.md` |
| `claude/skills/analyze-cause/SKILL.md` | 원인 분석 스킬 | `.claude/skills/analyze-cause/SKILL.md` |
| `notes/keep-1.md` | 지킬 기능 체크리스트와 정답 데이터셋 | `notes/keep-1.md` |
| `claude/skills/feature-tests/SKILL.md` | 테스트 작성 스킬 | `.claude/skills/feature-tests/SKILL.md` |
| `tests/test_1_features.py` · `test_1_problem.py` | 회귀 · 재현 테스트 | `catalog/tests/` |
| `harness/results/measure-before.json` | 수정 전 기준 측정 | `harness/results/1/measure-before.json` |
| `code/fix-1.patch` | `baseline-1` 대비 코드 변경 | `catalog/views.py` · `models.py` |
| `notes/review-1.md` | 코드 리뷰 결과 | `notes/review-1.md` |
| `claude/skills/review-diff/SKILL.md` · `fix-issue/SKILL.md` | 리뷰 · 수정 스킬 | `.claude/skills/` |
| `harness/results/measure-after.json` | 수정 후 측정 | `harness/results/1/measure-after.json` |
| `notes/summary-1.md` | 전후 비교표 | `notes/summary-1.md` |
| `harness/results/measure-repro.json` | 측정 원자료와 조건 | `harness/results/1/measure-repro.json` |

이 폴더는 2026-12-22 시점의 사본이다. 원본을 고쳐도 자동으로 바뀌지 않는다.

## 문제 재현 결과

처리 코드: `catalog.views.product_list`

| 화면 | 상품 수 | 쿼리 수 | 시간(중앙값 5회, PC마다 다름) |
|---|---|---|---|
| `/products/?category=cake` | 20 | 103 | 59.1ms |
| `/products/?category=bread` | 120 | 603 | 318.6ms |
| `/products/` | 600 | 3,002 | 1,644.5ms |

케이크 목록(쿼리 103개, 패턴 7가지)에서 반복되는 쿼리:

| 반복 횟수 | 조회 대상 |
|---|---|
| 40 | 리뷰 별점 합계와 개수(숨김 리뷰 제외) |
| 20 | 상품의 종류 |
| 20 | 상품의 재료 |
| 20 | 영업 중인 매장의 재고 합계 |

나머지 3개는 반복되지 않는 쿼리다.

## 수정 전 검사 결과

`check.py 1 --label before`: 회귀 테스트 7개 중 7개 통과, 재현 테스트 1개 중 0개 통과(상품 5개 → 쿼리 27개, 25개 → 127개). 재현 테스트는 고치기 전에 실패하는 것이 맞다.

## 수정 결과

| 화면 | 쿼리 수 (전 → 후) | 시간 중앙값 (전 → 후) |
|---|---|---|
| 케이크 | 103 → 4 | 55.6 → 8.6ms |
| 식빵·하드빵 | 603 → 4 | 322.8 → 25.1ms |
| 전체 | 3,002 → 3 | 1,597.5 → 108.3ms |

화면에 보이는 글자는 그대로다(표 해시 같음).

## 다시 재현하기

`module/app` 폴더에서 실행한다. 데이터 해시는 `c9df21e765bd`였다.

```powershell
.\.venv\Scripts\python.exe harness\check.py harness
.\.venv\Scripts\python.exe harness\measure.py 1 --label repro
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

쿼리 패턴은 `http://127.0.0.1:8001/products/?category=cake&sql=1`에서 본다.

## 다음 단계

문제 2·3 교안(`module-문제2-3.html`).
