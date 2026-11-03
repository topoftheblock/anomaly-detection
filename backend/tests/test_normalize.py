import datetime as dt

from app.symbolic import normalize


def test_parse_number_formats():
    assert normalize.parse_number("1,234.56") == 1234.56
    assert normalize.parse_number("1.234,56") == 1234.56
    assert normalize.parse_number("1,234") == 1234.0
    assert normalize.parse_number("12,5") == 12.5
    assert normalize.parse_number("EUR 99") == 99.0
    assert normalize.parse_number("n/a") is None


def test_parse_date_formats():
    expected = dt.date(2026, 3, 4)
    assert normalize.parse_date("2026-03-04") == expected
    assert normalize.parse_date("04.03.2026") == expected
    assert normalize.parse_date("March 4, 2026") == expected
    assert normalize.parse_date("4 March 2026") == expected
    assert normalize.parse_date("31.02.2026") is None


def test_currency_and_ids():
    assert normalize.parse_currency("€ 10") == "EUR"
    assert normalize.parse_currency("USD 10") == "USD"
    assert normalize.normalize_id("DE89 3704-0044") == "DE8937040044"
