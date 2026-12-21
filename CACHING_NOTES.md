# Recipe Box API — Caching Strategy

## Cache Configuration

- Backend: Flask-Caching SimpleCache
- Cache key: recipes:public:v1
- Timeout (TTL): 60 seconds
- Cached endpoint: Anonymous GET /recipes
- Concurrency protection: threading.RLock

## Cache Invalidation

The public recipe cache is invalidated immediately after
successful database commits for:

- POST /recipes
- PATCH /recipes/<recipe_id>
- DELETE /recipes/<recipe_id>

All successful recipe writes invalidate the public cache,
including writes involving private recipes. This ensures
changes in recipe visibility are also reflected correctly.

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

- MISS: Data retrieved from the database and cached.
- HIT: Data retrieved from the existing cache.
- BYPASS: Request bypasses caching.

GET /recipes also returns Cache-Control: no-store to
prevent client-side and intermediary storage.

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

SimpleCache and RLock are process-local. Multi-worker
deployments require a shared cache and an appropriate
cross-process consistency strategy.

Redis is a potential future improvement.

## Design Principle

Security, authorization, and data consistency take
priority over caching performance.
