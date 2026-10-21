from app.services.listings import DEFAULT_SORT, parse_sort


def test_parse_sort_default():
    a, b = parse_sort(None)
    c, d = parse_sort(DEFAULT_SORT)
    assert str(a) == str(c)
    assert str(b) == str(d)


def test_parse_sort_fields():
    for key in (
        "price_asc",
        "price_desc",
        "year_asc",
        "year_desc",
        "mileage_asc",
        "mileage_desc",
        "created_at_asc",
        "created_at_desc",
    ):
        primary, tie = parse_sort(key)
        assert primary is not None
        assert tie is not None


def test_parse_sort_invalid_falls_back():
    primary, _ = parse_sort("nope")
    fallback, _ = parse_sort("created_at_desc")
    assert str(primary) == str(fallback)
