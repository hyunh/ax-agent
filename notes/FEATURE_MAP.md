# 기능 · 코드 · 테스트 매핑

고친 파일이 어느 기능에 영향을 주는지 찾고, 그 기능의 테스트만 먼저 돌리는 데 쓴다. 선별 규칙과 유지 규칙은 CLAUDE.md 「공통 규칙」을 따른다. ID 형식은 「이름 규칙」의 「ID 규칙」을 따른다.

- 이 파일은 두 담당이 직접 쓰지 않는다. 두 담당의 보고를 받아 메인 대화가 한 번에 적는다.
- 코드 칸: `파일:함수`를 ` · `로 잇는다. **모든 화면이 실행하는 코드**에는 「공용」을 붙인다(그 파일이 바뀌면 테스트를 전부 돌린다).
- 테스트 칸: `테스트 ID → 테스트 이름`을 `<br>`로 잇는다. 테스트가 아직 없는 기능은 비워 둔다(ID 검사가 건너뛴다).
- 검증 기준 칸: `harness/CONTRACT-N.md`의 번호(R1 · G1 · P4 …).
- ID 검사: `catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`가 이 표를 읽어 형식 · 중복 · 테스트 주석과의 어긋남을 잡는다. 표의 행은 첫 칸이 `F-`로 시작해야 한다.
- 문제 1의 테스트는 베이스라인 뒤에 고치지 않는 규칙 때문에 주석에 ID를 붙이지 않았다. 이 표에만 ID가 있다.
- 문제 1에는 「공용」인 코드가 없다(목록 · 상세 화면에서만 실행된다).
- 문제 2 · 3 행(PRICING · PICKUP)은 원인 분석 단계의 제안이다. 코드 칸은 지금 코드 기준이고, 테스트 칸은 3단계에 채운다. 문제 2의 「공용」은 `context_processors.py` · `header_extra.html`(모든 화면이 실행)이다. 문제 3에는 「공용」이 없다. 수정 방법 A를 받으면 문제 2 코드 칸에 `catalog/pricing.py`를 더한다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list` · `catalog/urls.py` · `templates/catalog/product_list.html` | T-CATALOG-001-FUNC-001 → test_r1_only_active_products | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/models.py:Product.ingredient_names` · `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-003-FUNC-001 → test_r3_three_all_shown<br>T-CATALOG-003-FUNC-002 → test_r3_four_collapsed<br>T-CATALOG-003-FUNC-003 → test_r3_sorted_by_name | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/models.py:Product.stock_total` · `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-004-FUNC-001 → test_r4_open_stores_only_sum<br>T-CATALOG-004-FUNC-002 → test_r4_soldout_boundary | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | `catalog/models.py:Product.rating_summary` · `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-005-FUNC-001 → test_r5_hidden_excluded_and_rounded<br>T-CATALOG-005-FUNC-002 → test_r5_no_visible_reviews<br>T-CATALOG-005-FUNC-003 → test_r5_single_review_and_below_half | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `templates/catalog/product_list.html` · `catalog/urls.py` · `catalog/shop_views.py:product_detail` | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/views.py:product_list` · `catalog/models.py:Product.ingredient_names` · `catalog/models.py:Product.stock_total` · `catalog/models.py:Product.rating_summary` | T-CATALOG-007-FUNC-001 → test_r7_stock_change_visible_next_request<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_visible_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | `catalog/models.py:Product.rating_summary` · `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html` | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_matches_list | R8 |
| F-CATALOG-009 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list` · `catalog/models.py:Product.ingredient_names` · `catalog/models.py:Product.stock_total` · `catalog/models.py:Product.rating_summary` · `templates/catalog/product_list.html` | T-CATALOG-009-REG-001 → test_g1_query_count_does_not_grow | G1 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `catalog/pricing.py:unit_price` 공용 · `catalog/context_processors.py:member` 공용 | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `catalog/pricing.py:unit_price` 공용 · `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `templates/catalog/cart.html` · `templates/catalog/order_complete.html` | T-PRICING-002-FUNC-001 → test_p2_gold_price | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/pricing.py:unit_price` 공용 · `templates/catalog/cart.html` · `templates/catalog/order_complete.html` | T-PRICING-003-FUNC-001 → test_p3_line_amount_and_total<br>T-PRICING-003-FUNC-002 → test_p3_total_sums_lines | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | `templates/partials/header_extra.html` 공용 · `catalog/context_processors.py:member` 공용 · `catalog/pricing.py:discount_rate` 공용 · `bakery/settings.py` | T-PRICING-004-FUNC-001 → test_p4_banner_matches_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:order_create` · `catalog/pricing.py:unit_price` 공용 | T-PRICING-005-REG-001 → test_c1_cart_matches_detail | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `templates/partials/header_extra.html` 공용 · `catalog/context_processors.py:member` 공용 · `catalog/pricing.py` 공용 | T-PRICING-006-REG-001 → test_g1_follow_rate_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/pricing.py` 공용 · `templates/partials/header_extra.html` 공용 · `bakery/settings.py` | T-PRICING-007-REG-001 → test_g2_single_setting_read | G2 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new` · `reservations/models.py:Reservation` · `reservations/models.py:Notification` · `reservations/urls.py` · `templates/reservations/done.html` | T-PICKUP-001-FUNC-001 → test_ok_accepted_saves_reservation_and_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` · `reservations/models.py:PickupSetting` · `reservations/urls.py` | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_business_hours | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` · `reservations/urls.py` | T-PICKUP-003-FUNC-001 → test_rp3_pickup_at_least_two_hours_ahead | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` · `reservations/urls.py` | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` · `reservations/urls.py` | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new` · `reservations/models.py:DailyCapacity` · `reservations/urls.py` | T-PICKUP-006-FUNC-001 → test_rp6_daily_limit_same_time | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` · `reservations/urls.py` | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new` · `reservations/models.py:PickupSetting` · `reservations/urls.py` | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_and_other_day_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new` · `reservations/models.py:DailyCapacity` · `reservations/urls.py` | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day | C2 |
