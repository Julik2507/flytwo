from plugins.airbaltic.parser import AirbalticUrlParser

BASE_URL = (
    'https://www.airbaltic.com/en/book-flight'
    '?tripType=oneway'
    '&numAdt=1'
    '&originCode=RMO'
    '&destinCode=RIX'
    '&departure=2026-08-07'
)

def test_airbaltic_url_parser():
    url = BASE_URL

    result = AirbalticUrlParser(url).parse()

    assert result.src == 'RMO'
    assert result.dst == 'RIX'
    assert result.travel_date == '07.08.2026'


def test_airbaltic_url_parser_missing_origin():
    url = BASE_URL.replace('&originCode=RMO', '')

    result = AirbalticUrlParser(url).parse()

    assert result.src == ''
    assert result.dst == 'RIX'
    assert result.travel_date == '07.08.2026'


def test_airbaltic_url_parser_missing_destination():
    url = BASE_URL.replace('&destinCode=RIX', '')

    result = AirbalticUrlParser(url).parse()

    assert result.src == 'RMO'
    assert result.dst == ''
    assert result.travel_date == '07.08.2026'


def test_airbaltic_url_parser_missing_departure():
    url = BASE_URL.replace('&departure=2026-08-07', '')

    result = AirbalticUrlParser(url).parse()

    assert result.src == 'RMO'
    assert result.dst == 'RIX'
    assert result.travel_date == ''


def test_airbaltic_url_parser_invalid_date():
    url = BASE_URL.replace(
        '&departure=2026-08-07',
        '&departure=not-a-date'
    )

    result = AirbalticUrlParser(url).parse()

    assert result.src == 'RMO'
    assert result.dst == 'RIX'
    assert result.travel_date == ''


def test_airbaltic_can_parse():
    assert AirbalticUrlParser.can_parse(BASE_URL) is True


def test_airbaltic_cannot_parse_wizzair_url():
    url = (
        'https://www.wizzair.com/en-gb/booking/'
        'select-flight/RMO/RIX/2026-08-07'
    )

    assert AirbalticUrlParser.can_parse(url) is False


def test_airbaltic_cannot_parse_flyone_url():
    url = 'https://bookings.flyone.eu/FlightResult'

    assert AirbalticUrlParser.can_parse(url) is False