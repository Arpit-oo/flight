"""Pricing rules."""
from discounts import discount_rate


def line_total(price, qty):
    return price * qty


def order_total(items, customer_tier):
    subtotal = sum(line_total(i["price"], i["qty"]) for i in items)
    rate = discount_rate(customer_tier, subtotal)
    return round(subtotal * rate, 2)
