
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import aiohttp

from client import (
    Airport,
    BaseClient,
    ClientError,
    DestinationFare,
    FareStats,
    Flight,
)


class AirbalticClient(BaseClient):
    api_url = 'https://www.airbaltic.com/api/fsf'

    async def _refresh_token(self):
        """AirBaltic's fsf endpoint needs no authentication."""
        self._token = ''

    async def _request(
        self,
        path: str,
        params: dict[str, Any],
    ) -> dict[str, Any]:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f'{self.api_url}/{path}',
                params=params,
            ) as response:
                if response.status != 200:
                    raise ClientError(
                        f'{response.status}: {await response.text()}'
                    )
                return await response.json()

    async def airport_by_code(self) -> dict[str, Airport]:
        if self._airports_by_code:
            return self._airports_by_code

        async with aiohttp.ClientSession() as session:
            async with session.get(
                'https://www.airbaltic.com/api/orig-dest/en'
            ) as response:
                if response.status != 200:
                    raise ClientError(
                        f'{response.status}: {await response.text()}'
                    )

                data = await response.json()

        self._airports_by_code = {
            airport['code']: Airport(
                code=airport['code'],
                name=airport['apt'],
                country=airport['country'],
            )
            for airport in data['origData']['btOrigins'].values()
            if airport['isOrig'] and airport['isBtOrig']
        }

        return self._airports_by_code

    def _get_airport(self, code: str) -> Airport:
        if self._airports_by_code is None:
            self._airports_by_code = {}

        if code not in self._airports_by_code:
            self._airports_by_code[code] = Airport(
                code=code,
                name=code,
                country='',
            )

        return self._airports_by_code[code]

    async def _get_one_way(
        self,
        *,
        origin: str,
        destin: str,
        center: date,
        before: int,
        after: int,
        currency: str,
        from_airport: Airport,
        to_airport: Airport,
    ) -> list[Flight]:
        data = await self._request(
            'outbound',
            {
                'flightMode': 'oneway',
                'origin': origin,
                'destin': destin,
            },
        )

        start = center - timedelta(days=before)
        end = center + timedelta(days=after)

        flights: list[Flight] = []

        for item in data['data']:
            travel_date = date.fromisoformat(item['date'])

            if not start <= travel_date <= end:
                continue

            flights.append(
                Flight(
                    from_airport=from_airport,
                    to_airport=to_airport,
                    travel_date=travel_date,
                    currency=item.get('currency') or currency,
                    price=Decimal(str(item['price'])),
                    airline='airbaltic',
                )
            )

        return flights

    async def get_flights(
        self,
        *,
        dep: str,
        arr: str,
        dep_date: str,
        arr_date: str,
        currency: str,
        before: int = 10,
        after: int = 10,
        passengers: int = 1,
    ) -> tuple[list[Flight], list[Flight]]:
        """Retrieve outbound and inbound flights."""
        dep_airport = self._get_airport(dep)
        arr_airport = self._get_airport(arr)

        outbound = await self._get_one_way(
            origin=dep,
            destin=arr,
            center=date.fromisoformat(dep_date),
            before=before,
            after=after,
            currency=currency,
            from_airport=dep_airport,
            to_airport=arr_airport,
        )

        inbound = await self._get_one_way(
            origin=arr,
            destin=dep,
            center=date.fromisoformat(arr_date),
            before=before,
            after=after,
            currency=currency,
            from_airport=arr_airport,
            to_airport=dep_airport,
        )

        return outbound, inbound

    async def get_fare_stats(
        self,
        *,
        dep: str,
        travel_date: str,
        currency: str,
    ) -> FareStats:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                'https://www.airbaltic.com/api/banners/main',
                params={'language': 'en'},
            ) as response:
                if response.status != 200:
                    raise ClientError(
                        f'{response.status}: {await response.text()}'
                    )

                data = await response.json()

        if not data.get('success'):
            raise ClientError('Failed to retrieve AirBaltic fare stats')

        destination_fares = []

        for country_group in data.get('data', {}).get('banners', []):
            if not isinstance(country_group, list) or len(country_group) < 2:
                continue

            for item in country_group[1]:
                if item.get('origin') != dep:
                    continue

                destination_fares.append(
                    DestinationFare(
                        destination=item['dest'],
                        price=Decimal(str(item['price'])),
                        currency='EUR',
                        airline='airbaltic',
                    )
                )

        return FareStats(
            origin=dep,
            travelDate=travel_date,
            destinationFares=destination_fares,
        )
