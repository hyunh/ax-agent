"""회원 등급별 가격 계산. 목록 · 상세 · 장바구니 · 주문 · 배너가 모두 여기를 쓴다."""

from django.conf import settings


def discount_rate(tier):
    """등급의 할인율(%). 설정에서만 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def unit_price(price, tier):
    """정가에서 등급 할인율을 깎고 10원 미만을 버린 단가. 할인이 없으면 정가 그대로."""
    rate = discount_rate(tier)
    if rate == 0:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
