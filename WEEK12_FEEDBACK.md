# Week 12 — Instructor Feedback and Corrections

## 1. Three-Step Extension Initialization

The application uses the Flask application factory pattern with three-step extension initialization:

1. Create unbound extension instances in `app/extensions.py`.
2. Create the Flask application and load its environment-specific configuration in `create_app()`.
3. Bind the extensions to the configured application using `init_app()`.

The extensions include SQLAlchemy, Flask-Migrate, Flask-Caching, and Flask-Limiter.

This structure separates extension creation from application configuration and supports independent development and testing environments.

## 2. Removal of Direct SQLite Access

I removed the remaining direct `sqlite3` imports, deleted the legacy `app/db.py` helper, and removed its associated application teardown registration.

Database initialization, authentication tests, and database isolation verification now use SQLAlchemy.

SQLite-specific foreign key enforcement remains necessary because SQLite does not enable foreign key constraints by default. This is handled through a SQLAlchemy connection event without directly importing the `sqlite3` module.

## 3. Migration and Database Integrity

Both Alembic migrations were successfully applied:

- Baseline revision: `1ce194b24256`
- Ownership and role constraints: `44e4ab42a663`

Database integrity checks passed, foreign key enforcement was enabled, and no foreign key violations were detected.

Running database initialization a second time also confirmed that existing seed recipes were not duplicated.

## 4. Database Isolation Evidence

The standalone isolation test verified that development and testing use separate database files.

| Measurement | Before | After |
|---|---:|---:|
| Development users | 2 | 2 |
| Testing users | 0 | 1 |

Additional results:

- Test registration: HTTP 201
- Test login: HTTP 200
- JWT received: True
- Development seed user verified: True
- Development user found in testing: 0
- Testing user found in development: 0

Final result: SUCCESS — Database isolation verified.

## 5. Cache Invalidation Evidence

Live curl requests were executed against the local Flask application on port 5003.

### Cache behavior

| Request | HTTP status | X-Cache |
|---|---:|---|
| Anonymous GET /recipes | 200 | MISS |
| Repeated anonymous GET /recipes | 200 | HIT |
| Authenticated GET /recipes | 200 | BYPASS |
| POST /recipes | 201 | N/A |
| GET after creation | 200 | MISS |
| Repeated GET | 200 | HIT |

### Public-to-private transition

A demonstration recipe with ID 4 was created and cached as a public recipe.

The public cache was warmed before executing:

`curl -i -X PATCH http://127.0.0.1:5003/recipes/4 -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"is_public":false}'`

| Request | HTTP status | X-Cache |
|---|---:|---|
| Warm public cache | 200 | HIT |
| PATCH public recipe to private | 200 | N/A |
| Anonymous GET /recipes | 200 | MISS |
| Repeated anonymous GET /recipes | 200 | HIT |
| Anonymous GET /recipes/4 | 404 | N/A |
| Owner GET /recipes/4 | 200 | N/A |
| Authenticated GET /recipes | 200 | BYPASS |

All responses occurred at 11:47:05 GMT on December 10, 2026.

The anonymous recipe count decreased from three to two. The owner retained access to the private recipe.

This demonstrates immediate invalidation following a visibility change rather than waiting for the 60-second cache expiration.

### DELETE invalidation

The demonstration recipe was restored to public visibility and the public cache was populated before deletion.

`curl -i -X DELETE http://127.0.0.1:5003/recipes/4 -H "Authorization: Bearer $TOKEN"`

| Request | HTTP status | X-Cache |
|---|---:|---|
| Restore public visibility | 200 | N/A |
| Populate public cache | 200 | MISS |
| Confirm cached response | 200 | HIT |
| DELETE recipe 4 | 204 | N/A |
| GET after deletion | 200 | MISS |
| Repeated GET | 200 | HIT |
| Owner GET deleted recipe | 404 | N/A |

All responses occurred at 11:47:56 GMT on December 10, 2026.

The deleted recipe was immediately removed from the public cache.

## 6. Why I Introduced a Reentrant Lock

I introduced a reentrant lock to prevent a race condition between cache population and database mutations.

Without synchronization, one request could read an older public recipe list while another request changes a recipe to private, commits the change, and invalidates the cache. The first request could then repopulate the cache with outdated data, potentially exposing the newly private recipe.

Cache lookup and population, database mutation commits, and cache invalidation participate in the same locking protocol.

A reentrant lock allows the mutation handler to acquire the lock and then call the cache invalidation function, which acquires the same lock again, without deadlocking the thread.

This protects the process-local cache from stale repopulation caused by that race condition.

The sequential curl evidence verifies immediate invalidation, but it does not constitute a simultaneous-request concurrency test. The current lock is process-local and would require a different synchronization strategy in a distributed deployment.

## 7. Regression Testing

Final pytest results:

**55 passed in 57.84 seconds**

The regression suite covers authentication, authorization, recipe ownership, visibility, caching, and rate limiting.

## 8. Security and Repository Verification

The corrections were completed on the independent `week12-feedback` branch using a separate development database.

The final Git audit confirmed:

- No whitespace errors.
- No remaining matches for direct SQLite imports or legacy database helper calls in Python source files.
- The `.env` file remains ignored by Git.
- Only the intended source changes were present before documentation was added.

No actual JWT values, environment secrets, or database files are included in this report.