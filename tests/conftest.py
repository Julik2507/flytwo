import asyncio
import os
from decimal import Decimal

# pytest-xdist: every worker process gets its own database (<DB_NAME>_gw0, <DB_NAME>_gw1, ...), so workers
# don't drop each other's tables. This must run before `db` is imported, because the engine reads DB_NAME on import.
# Without xdist (or with -n 0) the variable is unset and DB_NAME is used as is. SQLite in memory ignores DB_NAME.
_worker = os.environ.get('PYTEST_XDIST_WORKER')
if _worker and os.environ.get('DB_NAME'):
    os.environ['DB_NAME'] = f'{os.environ["DB_NAME"]}_{_worker}'

import asyncpg
import pytest
from fakeredis import FakeAsyncRedis

from currency_converter import CurrencyConverter
from db import TEST_DB_PATTERN, ASession, Base, async_engine


def _check_test_database() -> None:
    """drop_all runs after every test, so never run against anything but SQLite or a dedicated *_test database."""
    if async_engine.url.get_backend_name() != 'sqlite' and not TEST_DB_PATTERN.search(async_engine.url.database or ''):
        raise RuntimeError('Tests must run on SQLite or on a database whose name ends with "_test" (or "_test_gwN")')


def pytest_configure(config) -> None:
    """Create the test database (the per-worker one under xdist) if it doesn't exist yet. Postgres only."""
    url = async_engine.url
    if url.get_backend_name() != 'postgresql':
        return

    _check_test_database()

    async def create_database() -> None:
        # connect to the maintenance database, which exists on every Postgres server
        conn = await asyncpg.connect(
            user=url.username, password=url.password, host=url.host, port=url.port, database='postgres'
        )
        try:
            if not await conn.fetchval('SELECT 1 FROM pg_database WHERE datname = $1', url.database):
                await conn.execute(f'CREATE DATABASE "{url.database}"')
        finally:
            await conn.close()

    asyncio.run(create_database())


@pytest.fixture(autouse=True)
async def setup_test_db():
    """
    Fixture to create database schema at the beginning of the test session.
    Ensures all tables are created before any tests run.
    """
    _check_test_database()

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    async with async_engine.begin() as conn:
        # drop tables after tests are done
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def session():
    async with ASession() as session:
        yield session


@pytest.fixture
def redis_fake():
    return FakeAsyncRedis()


@pytest.fixture
def redis_mock(monkeypatch, redis_fake):
    def mock_redis_factory(*args, **kwargs):
        return redis_fake

    # Patch the Redis constructor in redis.asyncio module
    monkeypatch.setattr('redis.asyncio.Redis', mock_redis_factory)

    yield


@pytest.fixture
def mock_currency_converter(monkeypatch):
    def make_mock(rates: dict[tuple[str, str], Decimal]):
        async def fake_convert(self, amount: Decimal, from_cur: str, to_cur: str) -> Decimal:
            if from_cur == to_cur:
                return amount
            rate = rates[(from_cur.upper(), to_cur.upper())]
            return amount * rate

        monkeypatch.setattr(CurrencyConverter, 'convert', fake_convert)

    return make_mock
