import pytest
from fakeredis import FakeRedis, FakeServer


@pytest.fixture
def redisdb():
    # A dedicated server, so that nothing is shared between the tests.
    return FakeRedis(server=FakeServer())
