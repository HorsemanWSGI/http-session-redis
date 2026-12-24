## Changelog

### 0.2.1 (2026-12-24)

- The documentation is now written in Markdown.

### 0.2 (2026-12-24)

- Requires Python 3.11 or newer and `http_session` 0.3 or newer.
- Added type annotations.
- Iterating over the store now yields the session ids.
- A `TTL` of `0` now means that the sessions do not expire,
  and logs a warning.
- The `delta` argument and attribute were renamed `TTL`.

### 0.1 (2023-07-06)

- First release
