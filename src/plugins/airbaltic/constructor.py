from url_constructor import BaseUrlConstructor


class AirbalticUrlConstructor(BaseUrlConstructor):
    url_prefix = 'https://www.airbaltic.com/en/book-flight'

    def construct(self) -> str:
        return f'{self.url_prefix}?tripType=oneway&numAdt=1&originCode={self.src.upper()}&destinCode={self.dst.upper()}&departure={self.travel_date:%Y-%m-%d}'