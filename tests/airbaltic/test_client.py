from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from client import Airport, Flight
from plugins.airbaltic.client import AirbalticClient

AIRBALTIC_RESPONSE = [
    {
        'date': '2026-06-03',
        'price': 49.99,
        'currency': 'EUR',
    },
    {
        'date': '2026-06-04',
        'price': 0,
        'currency': 'EUR',
    },  # should be skipped
]


def make_response(json_data, status: int = 200):
    response = AsyncMock()
    response.status = status
    response.json = AsyncMock(return_value=json_data)
    response.__aenter__ = AsyncMock(return_value=response)
    response.__aexit__ = AsyncMock(return_value=False)
    return response


def make_session(response):
    session = MagicMock()
    session.get = MagicMock(return_value=response)
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


def make_flight_response(flights):
    return make_response({'data': flights})


@pytest.fixture
def client():
    return AirbalticClient()


@pytest.fixture
def client_with_airports(client):
    client._airports_by_code = {
        'RMO': Airport(
            code='RMO',
            name='RMO',
            country='',
        ),
        'RIX': Airport(
            code='RIX',
            name='RIX',
            country='',
        ),
    }
    return client


class TestAirportByCode:
    async def test_returns_cached_result_without_request(
        self,
        client_with_airports,
    ):
        # Arrange
        expected = client_with_airports._airports_by_code

        # Act
        with patch('aiohttp.ClientSession') as mock_session:
            result = await client_with_airports.airport_by_code()

        # Assert
        assert result == expected
        mock_session.assert_not_called()

    async def test_fetches_airports_without_cache(self, client):
        # Arrange
        client._airports_by_code = None
        response = make_response(
            {
                'origData': {
                    'btOrigins': {
                        'RIX': {
                            'code': 'RIX',
                            'apt': 'Riga',
                            'country': 'Latvia',
                            'isOrig': True,
                            'isBtOrig': True,
                        },
                        'TLL': {
                            'code': 'TLL',
                            'apt': 'Tallinn',
                            'country': 'Estonia',
                            'isOrig': False,
                            'isBtOrig': True,
                        },
                    },
                },
            }
        )
        session = make_session(response)

        # Act
        with patch('aiohttp.ClientSession', return_value=session):
            result = await client.airport_by_code()

        # Assert
        assert result == {
            'RIX': Airport(code='RIX', name='Riga', country='Latvia'),
        }


class TestGetFlights:
    async def test_returns_parsed_outbound_and_inbound_flights(
        self,
        client_with_airports,
    ):
        # Arrange
        outbound_response = make_flight_response(
            [
                {
                    'date': '2026-06-03',
                    'price': 49.99,
                    'currency': 'EUR',
                },
            ]
        )

        inbound_response = make_flight_response(
            [
                {
                    'date': '2026-06-10',
                    'price': 59.99,
                    'currency': 'EUR',
                },
            ]
        )

        session = MagicMock()
        session.get = MagicMock(
            side_effect=[
                outbound_response,
                inbound_response,
            ]
        )
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)

        # Act
        with patch('aiohttp.ClientSession', return_value=session):
            outbound, inbound = await client_with_airports.get_flights(
                dep='RMO',
                arr='RIX',
                dep_date='2026-06-03',
                arr_date='2026-06-10',
                currency='EUR',
            )

        # Assert
        assert len(outbound) == 1
        assert outbound[0] == Flight(
            from_airport=Airport(
                code='RMO',
                name='RMO',
                country='',
            ),
            to_airport=Airport(
                code='RIX',
                name='RIX',
                country='',
            ),
            travel_date=date(day=3, month=6, year=2026),
            currency='EUR',
            price=Decimal('49.99'),
            airline='airbaltic',
        )

        assert len(inbound) == 1
        assert inbound[0] == Flight(
            from_airport=Airport(
                code='RIX',
                name='RIX',
                country='',
            ),
            to_airport=Airport(
                code='RMO',
                name='RMO',
                country='',
            ),
            travel_date=date(day=10, month=6, year=2026),
            currency='EUR',
            price=Decimal('59.99'),
            airline='airbaltic',
        )

    async def test_returns_zero_price_flights(
        self,
        client_with_airports,
    ):
        # Arrange
        response = make_flight_response(AIRBALTIC_RESPONSE)
        session = make_session(response)

        # Act
        with patch('aiohttp.ClientSession', return_value=session):
            outbound, _ = await client_with_airports.get_flights(
                dep='RMO',
                arr='RIX',
                dep_date='2026-06-03',
                arr_date='2026-06-10',
                currency='EUR',
            )

        # Assert
        assert [flight.price for flight in outbound] == [
            Decimal('49.99'),
            Decimal('0'),
        ]

    async def test_skips_flights_outside_date_window(
        self,
        client_with_airports,
    ):
        # Arrange
        response = make_flight_response(
            [
                {
                    'date': '2026-05-01',
                    'price': 30.00,
                    'currency': 'EUR',
                },
                {
                    'date': '2026-06-03',
                    'price': 49.99,
                    'currency': 'EUR',
                },
                {
                    'date': '2026-07-01',
                    'price': 70.00,
                    'currency': 'EUR',
                },
            ]
        )

        session = make_session(response)

        # Act
        with patch('aiohttp.ClientSession', return_value=session):
            outbound, _ = await client_with_airports.get_flights(
                dep='RMO',
                arr='RIX',
                dep_date='2026-06-03',
                arr_date='2026-06-10',
                currency='EUR',
                before=0,
                after=0,
            )

        # Assert
        assert len(outbound) == 1
        assert outbound[0].travel_date == date(
            day=3,
            month=6,
            year=2026,
        )

    async def test_sends_correct_outbound_request(
        self,
        client_with_airports,
    ):
        # Arrange
        response = make_flight_response([])
        session = make_session(response)

        # Act
        with patch('aiohttp.ClientSession', return_value=session):
            await client_with_airports.get_flights(
                dep='RMO',
                arr='RIX',
                dep_date='2026-06-03',
                arr_date='2026-06-10',
                currency='EUR',
            )

        # Assert
        first_call = session.get.call_args_list[0]

        _, kwargs = first_call

        assert kwargs['params'] == {
            'flightMode': 'oneway',
            'origin': 'RMO',
            'destin': 'RIX',
        }

    async def test_sends_correct_inbound_request(
        self,
        client_with_airports,
    ):
        # Arrange
        response = make_flight_response([])
        session = make_session(response)

        # Act
        with patch('aiohttp.ClientSession', return_value=session):
            await client_with_airports.get_flights(
                dep='RMO',
                arr='RIX',
                dep_date='2026-06-03',
                arr_date='2026-06-10',
                currency='EUR',
            )

        # Assert
        second_call = session.get.call_args_list[1]

        _, kwargs = second_call

        assert kwargs['params'] == {
            'flightMode': 'oneway',
            'origin': 'RIX',
            'destin': 'RMO',
        }


class TestGetFareStats:
    async def test_returns_fare_stats(self, client):
        response = make_response(
            {
                'success': True,
                'data': {
                    'banners': [
                        [
                            'Baltics',
                            [
                                {
                                    'origin': 'RMO',
                                    'dest': 'RIX',
                                    'price': 49.99,
                                },
                            ],
                        ],
                    ],
                },
            }
        )
        session = make_session(response)

        with patch('aiohttp.ClientSession', return_value=session):
            result = await client.get_fare_stats(
                dep='RMO',
                travel_date='2026-06-03',
                currency='EUR',
            )

        assert result.origin == 'RMO'
        assert result.travelDate == '2026-06-03'
        assert result.destinationFares[0].destination == 'RIX'
        assert result.destinationFares[0].price == Decimal('49.99')
