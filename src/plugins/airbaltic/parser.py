from datetime import datetime
from urllib.parse import parse_qs, urlparse

from parser import BaseUrlParser, ParsedUrl


class AirbalticUrlParser(BaseUrlParser):
    @classmethod
    def can_parse(cls, url: str) -> bool:
        return url.startswith('https://www.airbaltic.com/')

    def parse(self) -> ParsedUrl:
        parsed_url = urlparse(self.url)
        query_params = parse_qs(parsed_url.query)

        src = query_params.get('originCode', [''])[0]
        dst = query_params.get('destinCode', [''])[0]
        travel_date = query_params.get('departure', [''])[0]

        if travel_date:
            try:
                travel_date = datetime.strptime(travel_date, '%Y-%m-%d').strftime('%d.%m.%Y')
            except ValueError:
                travel_date = ''

        return ParsedUrl(src, dst, travel_date)