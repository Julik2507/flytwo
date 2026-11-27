import asyncio
import re
from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.ext.asyncio import AsyncAttrs, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.pool import NullPool

from conf import DB_HOST, DB_NAME, DB_PASS, DB_PORT, DB_USER
from logs import logger

ALCHEMY_ECHO = False
DESCRIBE = False

DEFAULT_RRULE = 'FREQ=HOURLY;INTERVAL=1'


class Base(DeclarativeBase, AsyncAttrs):
    """Base model"""


class Chat(Base):
    __tablename__ = 'chats'

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    schedule: Mapped[str] = mapped_column(String, default=DEFAULT_RRULE, server_default=text(f"'{DEFAULT_RRULE}'"))
    less: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text('true'))
    last_notified: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    premium: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text('false'))
    currency: Mapped[str] = mapped_column(String, default='EUR', server_default=text("'EUR'"))

    directions: Mapped[list['Direction']] = relationship(back_populates='chat', cascade='all, delete-orphan')


class FlightBase(Base):
    __abstract__ = True

    id: Mapped[int] = mapped_column(primary_key=True)
    src: Mapped[str] = mapped_column(String(3))
    dst: Mapped[str] = mapped_column(String(3))
    travel_date: Mapped[date] = mapped_column()
    price: Mapped[int] = mapped_column()


class Direction(FlightBase):
    __tablename__ = 'directions'

    chat_id: Mapped[int] = mapped_column(ForeignKey('chats.id'))
    notify_on_decrease: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=None)
    threshold: Mapped[int] = mapped_column(default=0, server_default=text('0'))

    chat: Mapped['Chat'] = relationship(back_populates='directions')

    __table_args__ = (UniqueConstraint('src', 'dst', 'chat_id', name='uix_src_dst_chat_id'),)


class Flight(FlightBase):
    __tablename__ = 'flights'
    __table_args__ = (UniqueConstraint('src', 'dst', 'travel_date', name='uix_src_dst_date'),)
    history: Mapped[list[dict[str, int | str]]] = mapped_column(JSON, default=[], server_default='[]')
    airline: Mapped[str] = mapped_column(String, default='flyone', server_default=text("'flyone'"), index=True)
    currency: Mapped[str] = mapped_column(String, default='EUR', server_default=text("'EUR'"))

    def __hash__(self) -> int:
        return hash(f'{self.airline}{self.src}{self.dst}{self.travel_date:%d.%m.%Y}')


class Setting(Base):
    __tablename__ = 'settings'

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String, unique=True)
    value: Mapped[str] = mapped_column(String)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text('true'))


connection_string = (
    f'postgresql+asyncpg://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
    if DB_PORT
    else 'sqlite+aiosqlite:///:memory:'  # for pytest
)


# asyncpg connections are bound to the event loop that opened them, and pytest runs every test in its own loop,
# so a connection pool can't be shared between tests. Disable pooling for the dedicated test database.
# a dedicated test database is named '<name>_test', or '<name>_test_gw0', '<name>_test_gw1', ... under pytest-xdist
TEST_DB_PATTERN = re.compile(r'_test(_gw\d+)?$')
IS_TEST_DB = bool(DB_NAME) and TEST_DB_PATTERN.search(DB_NAME) is not None

async_engine = create_async_engine(
    connection_string,
    pool_pre_ping=True,
    echo=ALCHEMY_ECHO,
    **({'poolclass': NullPool} if IS_TEST_DB else {}),
)
ASession = async_sessionmaker(
    bind=async_engine,
    expire_on_commit=False,
)


async def main():
    if DESCRIBE:
        from sqlalchemy.dialects.postgresql import dialect
        from sqlalchemy.sql.ddl import CreateTable

        for table in Base.metadata.sorted_tables:
            create_table_sql = f'{(CreateTable(table).compile(dialect=dialect()))}'
            logger.ingo(create_table_sql)
    else:
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)


if __name__ == '__main__':
    asyncio.run(main())
