# Recipe Box API — Caching Strategy

## Cache Configuration

- Backend: Flask-Caching SimpleCache
- Cache key: recipes:public:v1
- Timeout (TTL): 60 seconds
- Cached endpoint: Anonymous GET /recipes
- Concurrency protection: threading.RLock
- Cache implementation: `app/services/recipe_cache.py`
  (used by `app/routes/recipes.py`)

## Cache Invalidation

The public recipe cache is invalidated immediately after
successful database commits for:

- POST /recipes
- PATCH /recipes/<recipe_id>
- DELETE /recipes/<recipe_id>

All successful recipe writes invalidate the public cache,
including updates that change recipes from private to public
or vice versa. This ensures visibility changes are reflected
correctly.

Failed transactions do not invalidate the cache.

## Never-Cache Policy

- POST /register: Requires fresh validation, duplicate
  checks, and rate-limit enforcement.
- POST /login: Processes sensitive credentials and issues
  authentication tokens.
- POST /recipes: Creates data and must reflect transaction
  success and authenticated user identity.
- PATCH /recipes/<recipe_id>: Requires current authorization
  and accurate database updates.
- DELETE /recipes/<recipe_id>: Requires current authorization
  and successful deletion.
- Authenticated GET /recipes: May contain private,
  user-specific information.

## Cache Response Headers

- `X-Cache: MISS`: Data retrieved from the database and cached.
- `X-Cache: HIT`: Data retrieved from the server-side cache.
- `X-Cache: BYPASS`: Request bypasses server-side caching.
- `Cache-Control: no-store`: Sent on GET /recipes to prevent
  client-side and proxy caching.

## Smoke Test Results

Verified December 21, 2026:

| Operation | HTTP Status | Cache | Public Recipes |
|-----------|-------------|-------|----------------|
| Anonymous GET | 200 | MISS | 2 |
| Repeated GET | 200 | HIT | 2 |
| Authenticated POST | 201 | N/A | 3 |
| Anonymous GET | 200 | MISS | 3 |
| Repeated GET | 200 | HIT | 3 |

Successful POST invalidation was verified without
waiting for the cache timeout.

## Stale-Data Prevention

Without explicit invalidation, anonymous requests could
return outdated public recipes after a successful write
until the cached entry expires.

Invalidating after a successful commit ensures the next
anonymous request retrieves updated database contents
within the current application process.

## Known Limitations

`SimpleCache` and `RLock` are process-local. Multi-worker
deployments require a shared cache (e.g., Redis) and an
appropriate cross-process invalidation strategy.

Redis is a potential future improvement.

## Design Principle

Security, authorization, and data consistency take
priority over caching performance.

## Favorites Feature

The following endpoints are also excluded from caching:

- POST /recipes/<recipe_id>/favorite
- DELETE /recipes/<recipe_id>/favorite
- GET /favorites

Favorites contain user-specific information and must reflect
current ownership and recipe visibility.

All favorites responses use Cache-Control: no-store.
Favorite mutations do not invalidate the public recipe cache.

See FAVORITES_NOTES.md for the full design and test results.
