from pricing import order_total


def test_bronze_small():
    assert order_total([{"price": 10, "qty": 2}], "bronze") == 20.0


def test_gold_big():
    assert order_total([{"price": 50, "qty": 2}], "gold") == 85.0


def test_silver_small():
    assert order_total([{"price": 10, "qty": 1}], "silver") == 9.5


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn(); print("PASS", name)
            except AssertionError:
                print("FAIL", name)
