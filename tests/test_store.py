import json
import pytest
from cromlech.marshallers import JSONMarshaller
from freezegun import freeze_time
from http_session import Session
from http_session_redis import RedisStore


def test_store(redisdb):
    store = RedisStore(redisdb, 300)
    assert store.get('test') == {}
    store.set('test', {'this': 'is a session'})
    assert store.get('test') == {'this': 'is a session'}
    assert store.get('nothing') == {}


def test_timeout(redisdb):
    store = RedisStore(redisdb, 300)

    with freeze_time('2021-10-22 21:00:00'):
        assert store.get('test') == {}
        store.set('test', {'this': 'is a session'})
        assert store.get('test') == {'this': 'is a session'}

    with freeze_time('2021-10-22 21:04:59'):
        assert store.get('test') == {'this': 'is a session'}

    with freeze_time('2021-10-22 21:05:01'):
        assert store.get('test') == {}


def test_touch(redisdb):
    store = RedisStore(redisdb, 300)

    with freeze_time('2021-10-22 21:00:00'):
        store.set('test', {'this': 'is a session'})

    with freeze_time('2021-10-22 21:04:00'):
        store.touch('test')

    with freeze_time('2021-10-22 21:08:59'):
        assert store.get('test') == {'this': 'is a session'}

    with freeze_time('2021-10-22 21:09:01'):
        assert store.get('test') == {}


def test_iter(redisdb):
    store = RedisStore(redisdb, 300)
    assert list(store) == []
    store.set('test', {'this': 'is a session'})
    store.set('foo', {'bar': 'qux'})
    redisdb.set('unrelated', 'value')
    assert sorted(store) == ['foo', 'test']


def test_TTL(redisdb):
    assert RedisStore(redisdb, 300).TTL == 300


def test_set_overrides(redisdb):
    store = RedisStore(redisdb, 300)

    with freeze_time('2021-10-22 21:00:00'):
        store.set('test', {'this': 'is a session'})

    with freeze_time('2021-10-22 21:04:00'):
        store.set('test', {'foo': 'bar'})
        assert store.get('test') == {'foo': 'bar'}

    # Writing the session renews its lifespan.
    with freeze_time('2021-10-22 21:08:59'):
        assert store.get('test') == {'foo': 'bar'}

    with freeze_time('2021-10-22 21:09:01'):
        assert store.get('test') == {}


def test_get_does_not_renew(redisdb):
    store = RedisStore(redisdb, 300)

    with freeze_time('2021-10-22 21:00:00'):
        store.set('test', {'this': 'is a session'})

    with freeze_time('2021-10-22 21:04:00'):
        assert store.get('test') == {'this': 'is a session'}

    with freeze_time('2021-10-22 21:05:01'):
        assert store.get('test') == {}


@pytest.mark.parametrize('method', ['clear', 'delete'])
def test_delete(redisdb, method):
    store = RedisStore(redisdb, 300)
    store.set('test', {'this': 'is a session'})
    store.set('foo', {'bar': 'qux'})

    getattr(store, method)('test')
    assert store.get('test') == {}
    assert list(store) == ['foo']
    assert store.get('foo') == {'bar': 'qux'}


def test_missing(redisdb):
    store = RedisStore(redisdb, 300)
    store.touch('nothing')
    store.clear('nothing')
    store.delete('nothing')
    assert store.get('nothing') == {}
    assert redisdb.keys() == []


def test_default_prefix(redisdb):
    store = RedisStore(redisdb, 300)
    store.set('test', {'this': 'is a session'})
    assert redisdb.keys() == [b'session:test']


def test_prefixes_are_isolated(redisdb):
    first = RedisStore(redisdb, 300, prefix='first:')
    second = RedisStore(redisdb, 300, prefix='second:')
    first.set('test', {'id': 1})
    second.set('test', {'id': 2})
    second.set('foo', {'id': 3})
    assert first.get('test') == {'id': 1}
    assert second.get('test') == {'id': 2}
    assert list(first) == ['test']
    assert sorted(second) == ['foo', 'test']

    first.touch('foo')
    first.delete('test')
    assert first.get('test') == {}
    assert second.get('test') == {'id': 2}


def test_marshaller(redisdb):
    store = RedisStore(redisdb, 300, marshaller=JSONMarshaller)
    store.set('test', {'id': 1})
    assert json.loads(redisdb.get('session:test')) == {'id': 1}
    assert store.get('test') == {'id': 1}


def test_session(redisdb):
    """The store, used through the `Session` of `http_session`.
    """
    store = RedisStore(redisdb, 300)

    with freeze_time('2021-10-22 21:00:00'):
        session = Session('test', store, new=True)
        session['count'] = 1
        session.persist()

    with freeze_time('2021-10-22 21:04:00'):
        session = Session('test', store)
        assert session['count'] == 1
        session.persist()  # Unmodified : the session is touched.

    with freeze_time('2021-10-22 21:08:59'):
        assert Session('test', store)['count'] == 1

    with freeze_time('2021-10-22 21:09:01'):
        assert dict(Session('test', store)) == {}


@pytest.mark.parametrize('prefix', [
    'é:', 'a*:', 'a?:', 'app[1]:', 'a\\:', ''
])
def test_iter_literal_prefix(redisdb, prefix):
    store = RedisStore(redisdb, 300, prefix=prefix)
    store.set('test', {'this': 'is a session'})
    store.set('foo', {'bar': 'qux'})
    assert sorted(store) == ['foo', 'test']


@pytest.mark.parametrize('prefix, other', [
    ('a*:', 'abc:'), ('a?:', 'ab:'), ('app[1]:', 'app1:')
])
def test_iter_ignores_similar_prefix(redisdb, prefix, other):
    store = RedisStore(redisdb, 300, prefix=prefix)
    RedisStore(redisdb, 300, prefix=other).set('test', {'id': 1})
    assert list(store) == []


def test_no_TTL(redisdb):
    store = RedisStore(redisdb, 0)

    with freeze_time('2021-10-22 21:00:00'):
        store.set('test', {'this': 'is a session'})
        store.touch('test')

    with freeze_time('2031-10-22 21:00:00'):
        assert store.get('test') == {'this': 'is a session'}


def test_TTL_warning(redisdb, caplog):
    RedisStore(redisdb, 300)
    assert caplog.records == []

    RedisStore(redisdb, 0)
    record, = caplog.records
    assert record.name == 'http_session_redis.store'
    assert record.levelname == 'WARNING'
    assert 'RedisStore created with TTL=0' in record.getMessage()
    assert 'never expire' in record.getMessage()
