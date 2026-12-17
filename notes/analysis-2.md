# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

담당 서브에이전트가 `analyze-cause` 절차로 분석한 메모다. 메인 대화가 옮겨 적었다. 코드는 고치지 않았다.

## 원인
회원가 계산이 화면마다 따로 적혀 있다. 이 중 장바구니만 규칙(P2)과 다르게 끝자리를 처리한다. 장바구니 · 주문 · 헤더 배너는 설정 `MEMBER_DISCOUNT_RATES`도 읽지 않는다.

| 화면 | 코드(직접 열어 읽음) | 계산 | 결과 | 잰 값(measure-repro.json) |
|---|---|---|---|---|
| 목록 | `catalog/templatetags/member.py:16-18` | 4350×(100−10)//100 = 3915 → 3915−3915%10 | 3,910 | 3,910 |
| 상세 | `catalog/shop_views.py:17-19` | 위와 같음 | 3,910 | 3,910 |
| 장바구니 | `catalog/shop_views.py:70` `int(Decimal(product.price*0.9).quantize(Decimal("1E1"), ROUND_HALF_UP))` | 4350*0.9 = 3915.0 → 10 단위 half-up 반올림 | **3,920** (×2 = 7,840) | 3,920 / 7,840 |
| 주문 | `catalog/shop_views.py:92` `int(product.price*0.9)//10*10` | int(3915.0)=3915 → //10*10 | 3,910 (×2 = 7,820) | 3,910 / 7,820 |
| 배너 | `templates/partials/header_extra.html:11` | 글자 「골드 회원 10% 할인」을 직접 적음 | 10% | 10% |

- 기준 대조: 원인으로 든 계산(3915를 10 단위로 `ROUND_HALF_UP` 하면 3,920, 버리면 3,910)으로 두 금액이 모두 나온다. 담당이 파이썬으로 `3915.0 3920 3910 3915`를 확인했다.
- 장바구니만 틀린 이유: 일의 자리 5를 버리지 않고 올림(half-up)하기 때문이다. 어떤 가격에서 어긋나는지는 추측이다.
- 15%로 덮어쓴 측정과 대조: 목록 · 상세 3,690원(설정을 따름). 장바구니 3,920원 · 주문 3,910원 · 배너 10%(따르지 않음). 코드에서 읽은 구조(목록 · 상세만 설정을 읽음)와 맞는다. 설정 반영 2/5.
- 추측: float 0.9 곱셈 때문에 어떤 정가에서는 정확히 나눠떨어지는 값이 한 단위 어긋날 수 있다. 직접 재지 않았다. 고치면 정수 계산으로 없어진다.

## 방법 두 가지 비교

| 구분 | A. 공용 모듈 `catalog/pricing.py` 신설(추천) | B. 장바구니 · 주문 · 배너만 최소 수정 |
|---|---|---|
| 바꾸는 파일 | `pricing.py`(새) · `shop_views.py` · `templatetags/member.py` · `context_processors.py` · `header_extra.html` = 5개 | `shop_views.py` · `context_processors.py` · `header_extra.html` = 3개 |
| 화면 금액 | 그대로 (목록 · 상세 3,910, 장바구니 · 주문 3,910, 합계 7,820) | 그대로 |
| 제약 1 · 2 (설정 한 곳, 끝자리 규칙 화면 코드에 없음) | 지킨다. 설정 참조 1곳, 끝자리 규칙 1곳 | 상세(`shop_views.py:17-19`)와 목록 필터(`member.py:16-18`)가 설정 읽기와 끝자리 규칙을 따로 갖는다. 설정 참조 2곳으로 남아 G2(1곳) 실패 |
| 15%로 바꿀 곳 | 1곳(설정) | 1곳(설정), 단 규칙이 두 군데 중복 |
| 위험 | 5개 파일이 얽힌다(목록 필터 · 모든 화면의 컨텍스트 프로세서 포함) | G2를 못 맞춰 다시 고쳐야 한다. 새 규칙 중복이 생길 수도 있다 |

추천은 A다. 스킬의 기본 기준은 「파일이 적은 쪽」인데 B는 G2(설정 참조 1곳 · 하드코딩 0곳)를 만족하지 못한다. 설정 읽기를 한 곳에 두려면 공용 모듈이 필요하다. `harness/problems/p2_member_price.py`의 APP_CODE에 `catalog/pricing.py`가 이미 있는 점도 같은 방향이다.

## 검색 근거 (검색어 · 나온 줄)
- `MEMBER_DISCOUNT` 앱 코드 전체: `bakery/settings.py:69`(`{"basic": 0, "gold": 10}`) · `shop_views.py:17` · `templatetags/member.py:16`. 읽는 곳은 2곳이다.
- `0.9`: `shop_views.py:70` · `shop_views.py:92`(주석 :69 포함). `10%`: `header_extra.html:11`(+ `shop_views.py:69` 주석).
- `catalog.context_processors.member`: `bakery/settings.py:43`. `header_extra`: `templates/base.html:57`. 그래서 두 파일은 모든 화면이 실행한다.
- `member_price` 필터: `templates/catalog/product_list.html:22`. 상세 컨텍스트 `member_price`: `templates/catalog/product_detail.html:9`.
- `cart_view`: `urls.py:12`, 출력 `cart.html:13,15,20`. `order_create`: `urls.py:15`, 출력 `order_complete.html:12,14,19`. `product_detail`: `urls.py:10`.

## 15%로 바꿀 때 고칠 곳 수 (지금 코드): 4곳
측정 도구의 「15%로 바꿀 곳」도 4다.

| 곳 | 파일:줄 | 검색어 | 나온 줄 |
|---|---|---|---|
| 설정(운영팀 몫, 제약 3) | `bakery/settings.py:69` | `MEMBER_DISCOUNT_RATES =` | `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}` |
| 장바구니 | `catalog/shop_views.py:70` | `0.9` | `unit_price = int(Decimal(product.price * 0.9).quantize(...` |
| 주문 | `catalog/shop_views.py:92` | `0.9` | `unit_price = int(product.price * 0.9) // 10 * 10` |
| 배너 | `templates/partials/header_extra.html:11` | `10%` | `...골드 회원 10% 할인</span>` |

목록 · 상세는 설정을 읽어서 고칠 필요가 없다. 고친 뒤 목표는 1곳(설정)이다.

## 영향 범위
- 수정 파일: `catalog/pricing.py`(새) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py`(제약 3) · `cart.html` · `order_complete.html` · `product_detail.html` · `product_list.html`(금액을 그대로 출력할 뿐) · `models.py` · `urls.py` · `views.py` · `reservations/` · `docs/` · `harness/` · 테스트 · seed · `diagnostics.py`
- 함께 영향받는 화면: 목록 골드 회원가 칸 · 상세 회원가 · 장바구니 · 주문 완료 · 모든 화면 머리글 배너
- 공용: `context_processors.py` · `header_extra.html`(모든 화면이 실행). `pricing.py`도 컨텍스트 프로세서가 쓰면 공용이 된다.
- 지킬 기능 후보: P1 일반 정가, P2 회원가 공식, P3 줄 금액 · 합계, P4 배너 = 할인율, C1 · G1 · G2.
- 수정 시 지킬 제약: 금액 표시 형식(「3,910원」) · 화면 구성은 그대로(제약 4), 설정값은 안 바꾼다(제약 3).

## 체크리스트에 없는 영향 기능
- `notes/keep-2.md`에는 「★ F-PRICING-001 일반 등급 정가」 예시 줄뿐이다. P2 · P3 · P4 · C1 · G1 · G2에 해당하는 줄은 3단계에서 채운다.
- 모든 화면 머리글의 배너(P4와 같은 기능이지만 모든 화면에서 보이는지는 별도 확인)와 상품 목록의 골드 회원가 칸(P2)은 체크리스트에 더할지 사람이 판단한다.

## 사람이 판단할 것
추천 방법 A(5개 파일, 새 파일 1개)를 받을지, B(3개 파일)로 가고 G2 미충족을 감수할지.
