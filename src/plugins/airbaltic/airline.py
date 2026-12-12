from airline import Airline
from plugins.airbaltic.client import AirbalticClient
from plugins.airbaltic.constructor import AirbalticUrlConstructor
from plugins.airbaltic.parser import AirbalticUrlParser


class Airbaltic(Airline):
    name = 'airbaltic'
    url_parser_cls = AirbalticUrlParser
    url_constructor_cls = AirbalticUrlConstructor
    client_cls = AirbalticClient
