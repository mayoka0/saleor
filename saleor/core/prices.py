from collections.abc import Iterable, Iterator
from decimal import Decimal
from typing import TYPE_CHECKING

from babel.numbers import get_currency_precision
from prices import Money, TaxedMoney, TaxedMoneyRange

from saleor import settings

if TYPE_CHECKING:
    from django.db.models import Model


# The maximum price value we can save in the database
MAXIMUM_PRICE = (
    10 ** (settings.DEFAULT_MAX_DIGITS - settings.DEFAULT_DECIMAL_PLACES) - 1
)


def quantize_price[PriceType: (TaxedMoney, Money, Decimal, TaxedMoneyRange)](
    price: PriceType, currency: str
) -> PriceType:
    precision = get_currency_precision(currency)
    number_places = Decimal(10) ** -precision
    return price.quantize(number_places)


def discount_line_totals(
    line_totals: list[Money], discount: Money, *, subtotal: Money | None = None
) -> Iterator[Money]:
    """Distribute a discount proportionally across the line totals."""
    currency = discount.currency
    remaining_total = sum(line_totals, Money(0, currency))
    if not discount.amount or not remaining_total.amount:
        yield from line_totals
        return

    subtotal = subtotal or remaining_total
    remaining_discount = min(discount, remaining_total)
    for line_total in line_totals:
        remaining_total -= line_total
        share = quantize_price(line_total / subtotal * discount, currency)
        # Leave only as much discount as the remaining lines can absorb.
        minimum_discount = remaining_discount - remaining_total
        line_discount = min(
            max(share, minimum_discount), remaining_discount, line_total
        )
        remaining_discount -= line_discount
        yield line_total - line_discount


def quantize_price_fields(model: "Model", fields: Iterable[str], currency: str) -> None:
    for field in fields:
        setattr(
            model, field, quantize_price(getattr(model, field) or Decimal(0), currency)
        )
