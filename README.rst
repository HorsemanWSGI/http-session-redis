http-session-redis
******************

Implementation of HTTP sessions using Redis as a backend::

    import redis
    from http_session_redis import RedisStore

    store = RedisStore(redis.Redis(), 300)

The client must not be created with ``decode_responses=True``: the sessions
are stored as bytes, which the client would then try to decode as text.

The second argument is the lifespan of the sessions, in seconds. With ``0``,
the sessions never expire in the store: they stay usable until they are
deleted, and the abandoned ones accumulate. The store logs a warning when it
is created that way.
