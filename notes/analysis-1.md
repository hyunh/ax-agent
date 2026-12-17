# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

코드는 고치지 않았다. 아래는 모두 직접 열어 본 코드(파일:줄)와 `harness/CONTRACT-1.md` 「문제 기록」의 측정값에 근거한다.

## 1. 왜 느린가

요청 `/products/` → `catalog/urls.py:11` → 뷰 `catalog/views.py:27` `product_list` → 템플릿 `templates/catalog/product_list.html` → 모델 `catalog/models.py`.

뷰는 상품을 `Product.objects.filter(is_active=True).order_by(...)`로 한 번에 읽는다(`views.py:29`). `select_related` · `prefetch_related`가 없다. 그래서 템플릿이 상품 줄마다 관련 데이터를 따로 DB에서 읽는다(상품마다 쿼리가 나가는 N+1).

| 줄마다 나가는 쿼리 | 어디서 | 몇 번 |
|---|---|---|
| 종류 이름 | `product_list.html:20` `product.category.name` — 종류가 미리 읽히지 않아 | 1 |
| 주요 재료 | `product_list.html:23` → `models.py:54` `self.ingredients.order_by("name")` | 1 |
| 재고 | `product_list.html:24` → `models.py:62` `self.stocks.filter(store__is_open=True).aggregate(...)` | 1 |
| 별점 | `product_list.html:27`에서 `product.rating_summary`를 **두 번** 부른다(`muted` 판단 + 글자) → `models.py:68` `self.reviews.filter(...).aggregate(...)` | 2 |
| 합계 | | **5** |

줄과 무관하게 고정으로 나가는 쿼리: 상품 목록 1(`views.py:29`) + 종류 필터 막대 1(`views.py:9~13` `category_nav`, 템플릿에서 `categories`를 돌 때) = 2. `?category=`를 고르면 `get_object_or_404(Category)`(`views.py:33`) 1이 더해진다.

**계산한 쿼리 수 = 5N + 2 (종류를 고르면 +1)**, N = 상품 수.

| 화면 | N | 계산 | 잰 값 | 맞나 |
|---|---|---|---|---|
| 케이크 | 20 | 5×20+2+1 = 103 | 103 | 맞다 |
| 식빵·하드빵 | 120 | 5×120+2+1 = 603 | 603 | 맞다 |
| 전체 | 600 | 5×600+2 = 3,002 | 3,002 | 맞다 |

계산과 잰 숫자가 세 화면 모두 맞으므로 이것을 원인으로 본다. 시간(18.6 → 105.9 → 525.8ms)이 상품 수에 비례해 느는 것과도 맞는다.

(참고: `CONTRACT-1.md` 재현 표 아래 줄에는 앞서 「5N+2」로만 적었는데, 종류를 고른 화면은 +1이라 그 줄을 이 분석에 맞춰 고쳤다.)

## 2. 어떻게 고칠까 — 두 방법

핵심은 「줄마다 쿼리」를 「한 번에 모아 읽기」로 바꾸는 것이다. 단, 화면에 보이는 값(R1~R7)은 그대로여야 한다.

### 방법 A (추천): 뷰에서 미리 읽고, 모델 속성은 읽어 둔 값으로 계산 — 파일 2개
- `catalog/views.py`: `product_list`의 상품 쿼리에 `select_related("category")`와 `prefetch_related`(재료 · 재고(매장 포함) · 리뷰)를 붙인다. 쿼리는 상품 1 + 종류 필터 막대 1 + 미리 읽기 3 = **5개 안팎으로 고정**(종류를 고르면 +1).
- `catalog/models.py`: `ingredient_names` · `stock_total` · `rating_summary`가 DB에 다시 묻지 않고(`.order_by` · `.filter` · `.aggregate`는 미리 읽은 값을 못 쓴다) 미리 읽은 `.all()`을 파이썬으로 정렬 · 걸러 · 합한다. 규칙은 그대로 옮긴다: 재료 가나다순 3개 + 「외 N개」(R3), 영업 중인 매장 재고만 합산 · 0이면 「품절」(R4), 숨김 리뷰 제외 · ROUND_HALF_UP(R5).
- 템플릿은 그대로다.

### 방법 B: DB에서 합계를 한 번에 계산해 붙인다 — 파일 3개
- `views.py`에서 `annotate`(Subquery 등)로 재고 합 · 별점 합 · 리뷰 수를 상품 줄에 붙이고, 템플릿이 `product.stock_total` 대신 붙은 값을 읽게 바꾼다.
- 단점: 재고 · 리뷰를 함께 `Sum`하면 줄이 곱해져 합이 틀어지므로 Subquery로 따로 계산해야 한다. 같은 이름의 모델 속성(`@property`)과 `annotate` 이름이 부딪히니 이름을 새로 지어야 하고, 그래서 `product_list.html`도 고쳐야 한다. 재료(`ingredient_names`)는 어차피 미리 읽기가 필요해 `models.py`도 건드린다. 반올림 · 「리뷰 없음」 형식 처리가 뷰 · 템플릿으로 흩어진다.

| | 방법 A | 방법 B |
|---|---|---|
| 바꾸는 파일 | 2 (`views.py` · `models.py`) | 3 (`views.py` · `models.py` · `product_list.html`) |
| 화면 값이 그대로인가 | 템플릿이 그대로라 형식이 그대로 | 값 계산이 템플릿 · 뷰로 옮겨 가 형식이 어긋날 위험 |
| 제약 | 제약 1(한 화면에 모두) · 제약 2(결과 저장 안 함 → R7) 지킴 | 같음 |

**추천: 방법 A.** 화면 값을 그대로 두고 바꾸는 파일이 더 적다. 요청마다 미리 읽으므로 캐시처럼 예전 값을 보여 주지 않아 R7도 지킨다.

주의할 점(방법 A):
- 파이썬 정렬은 DB의 `order_by("name")`과 같아야 한다 — 한글은 둘 다 글자 코드 순이라 같지만, 재료 이름이 같은 경우는 없다(`Ingredient.name`이 `unique`) → 영향 없음.
- `rating_summary` · `stock_total`이 미리 읽지 않은 곳(상세 화면)에서도 돌아야 한다. 그때는 `.all()`이 쿼리를 한 번 낸다(상세 화면은 한 상품이라 문제 없다).
- 반올림은 `Decimal` + `ROUND_HALF_UP`을 그대로 유지한다(파이썬 `round()`로 바꾸면 4.25가 4.2가 된다 — `docs/rules-1.md` 「용어 · 참고」).

### 수정 파일을 이 둘로 정한 근거 (검색 결과)

| 검색 | 결과 | 뜻 |
|---|---|---|
| `\.(category\|ingredients\|stocks\|reviews)\b` (앱 코드 · 템플릿, 테스트 · seed 제외) | 목록 화면 쿼리는 `models.py:54,62,68`과 `product_list.html:20` 네 곳. `shop_views.py:24~26`은 상세 화면 자기 쿼리. `reservations/new.html:15`는 `reservations/views.py:21`이 이미 `select_related("category")` | 앞 세 곳은 속성 안의 `.order_by` · `.filter().aggregate`라 미리 읽은 값을 못 쓴다 → **`models.py`를 고쳐야 한다**. 종류 이름은 뷰의 `select_related`로 풀린다 |
| `product_list` | 뷰 정의는 `views.py:27` 하나(`urls.py:9`). 나머지는 모두 `{% url %}` 링크 | 미리 읽기를 붙일 곳은 상품 쿼리가 있는 `views.py:29` → **`views.py`를 고친다**. 링크 걸린 템플릿은 바꿀 이유가 없다 |
| `ingredient_names\|stock_total\|rating_summary` | 정의 `models.py:52,60,66`, 사용 `product_list.html:23,24,27` · `product_detail.html:21` | 속성 이름 · 결과 글자를 유지하면 **템플릿은 안 고쳐도 된다**. `rating_summary`만 상세에서도 쓰여 영향 범위에 상세가 든다 |

## 3. 영향 범위

바꿀 코드를 쓰는 곳을 검색한 결과(`grep ingredient_names|stock_total|rating_summary`):

| 바꿀 코드 | 쓰는 곳 |
|---|---|
| `Product.ingredient_names` | `templates/catalog/product_list.html:23` 만 |
| `Product.stock_total` | `templates/catalog/product_list.html:24` 만 |
| `Product.rating_summary` | `templates/catalog/product_list.html:27`(두 번) · **`templates/catalog/product_detail.html:21`**(상품 상세의 리뷰 제목 옆 평균) |
| `catalog/views.py` `product_list` | URL `catalog:product_list` 하나. 홈 · 상세 · 주문 완료의 링크는 이 주소로 가기만 한다. `category_nav`는 건드리지 않는다(홈 `views.py:22`도 쓴다). |

**함께 영향받는 화면**
- 상품 목록 `/products/` · `/products/?category=<slug>` — 직접 고치는 화면
- 상품 상세 `/products/<slug>/` — `rating_summary`를 같이 쓴다

**지킬 기능** (체크리스트 `notes/keep-1.md`에는 첫 예시 한 줄(재고 품절)만 있어, 아래가 대부분 빠져 있다 — 사람이 정할 것)
- 목록: 판매 중인 상품만 보인다(R1) · 종류 순서 → 상품명 가나다순(R2) · 주요 재료 3개 + 「외 N개」(R3) · ★ 영업 매장 재고 합과 「품절」(R4) · ★ 숨김 뺀 별점 평균 · 리뷰 수 · 「리뷰 없음」(R5) · 상품명 링크(R6) · 재고 · 리뷰 변경이 다음 요청에 바로 보임(R7)
- ★ 상세: 리뷰 제목 옆 평균 별점 — 지킬 기능 표에 없는 **새 기능**. 체크리스트에 더해 테스트로 지켜야 한다.
- 새 상품 수가 늘어도 쿼리 수가 같다(재현 G1).
