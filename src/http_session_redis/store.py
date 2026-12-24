import logging
import re
import redis
import typing as t
from http_session.meta import Store, SessionData
from cromlech.marshallers import (  # type: ignore[import-untyped]
    Marshaller, PickleMarshaller)


logger = logging.getLogger(__name__)


class RedisStore(Store):
    """Redis based HTTP session.
    """

    def __init__(self,
                 redis: redis.Redis,
                 TTL: int,
                 prefix: str = 'session:',
                 marshaller: t.Type[Marshaller] = PickleMarshaller) -> None:
        if not TTL:
            logger.warning(
                '%s created with TTL=%r: the sessions will never expire in '
                'the store. They stay usable until they are deleted, and '
                'the abandoned ones accumulate.', type(self).__name__, TTL)
        self.TTL: int = TTL  # timedelta in seconds. 0 : no expiration.
        self.redis = redis
        self.marshaller = marshaller
        self.prefix = prefix

    def __iter__(self) -> t.Iterator[str]:
        # The prefix is matched literally, not as a glob-style pattern.
        prefix = re.sub(r'([*?\[\]\\])', r'\\\1', self.prefix)
        for key in self.redis.scan_iter(f'{prefix}*'):
            yield str(key, 'utf-8')[len(self.prefix):]

    def get(self, sid: str) -> SessionData:
        key = self.prefix + sid
        data = self.redis.get(key)
        if data is None:
            return self.new()
        session: SessionData = self.marshaller.loads(data)
        return session

    def set(self, sid: str, session: SessionData) -> None:
        key = self.prefix + sid
        data = self.marshaller.dumps(session)
        self.redis.set(key, data, ex=self.TTL or None)

    def clear(self, sid: str) -> None:
        key = self.prefix + sid
        self.redis.delete(key)

    delete = clear

    def touch(self, sid: str) -> None:
        if self.TTL:
            key = self.prefix + sid
            self.redis.expire(key, self.TTL)

    def new(self) -> SessionData:
        return {}
