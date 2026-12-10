# Architecture Review Ticket

**Course:** BE105 - Advanced Backend Concepts and Microservices
**Assignment:** Week 4 - Architecture Review
**Project:** Recipe Box API
**Author:** Danielle Dominguez
**Date:** December 10, 2026
**Branch:** be105-microservices

## (1) Ownership table

| Component | Port | Ownership | Database |
|---|---|---|---|
| API Gateway | 5000 | Routing, internal credentials, response composition, timeouts and failure handling | None |
| Users Service | 5001 | Registration, authentication, passwords, JWT issuance, identity and roles | users.db |
| Recipes Service | 5002 | Recipe content, visibility, CRUD operations and ownership enforcement | recipes.db |

The original monolithic application used SQLAlchemy User and Recipe relationships and a shared database foreign key to represent ownership.

I retired the cross-service relationship-based ownership check and replaced it with a scalar owner_id compared against the verified user ID or administrator role.

The Recipes Service validates the JWT locally and requests current identity and role information from the Users Service.

Each service owns its own database. The gateway does not own a business database.

The original monolithic application and database were preserved. The microservices use separate databases and synthetic demonstration data.

## (2) Trust boundaries

### User JWT verification

The Recipes Service validates user JWTs using the shared secret and HS256.

Validation includes signature, expiration, subject, issued-at claim, issuer and audience.

The Recipes Service also obtains current identity and role information from the Users Service.

Missing or invalid JWT credentials on protected operations return HTTP 401 Unauthorized.

    {"error":"log in first"}

### Internal service authentication

The INTERNAL_SERVICE_TOKEN environment variable stores a separate internal credential.

The credential is transmitted using the X-Internal-Service-Token HTTP header and verified using a constant-time comparison.

Missing or incorrect internal credentials return HTTP 403 Forbidden.

    {"error":"invalid internal service token"}

The gateway injects its own internal credential rather than trusting a client-supplied internal header.

### Curl rejection evidence

The following commands reproduce the verified rejection scenarios. TOKEN and SERVICE_TOKEN must contain valid credentials, and all three services must be running.

Valid user JWT without an internal service token:

    curl -i -X POST http://127.0.0.1:5002/recipes \
      -H "Authorization: Bearer $TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"title":"Boundary Test","ingredients":"Test"}'

Verified result: HTTP 403 Forbidden.

Valid internal service token with an invalid user JWT:

    curl -i -X POST http://127.0.0.1:5002/recipes \
      -H "X-Internal-Service-Token: $SERVICE_TOKEN" \
      -H "Authorization: Bearer invalid-jwt" \
      -H "Content-Type: application/json" \
      -d '{"title":"Boundary Test","ingredients":"Test"}'

Verified result: HTTP 401 Unauthorized.

Incorrect internal service token with a valid user JWT:

    curl -i -X POST http://127.0.0.1:5002/recipes \
      -H "X-Internal-Service-Token: invalid-service-token" \
      -H "Authorization: Bearer $TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"title":"Boundary Test","ingredients":"Test"}'

Verified result: HTTP 403 Forbidden.

Public recipe GET requests intentionally allow anonymous access when the internal service token is valid.

Protected write operations require valid user authentication.

Automated trust boundary verification:

    python -m pytest integration_tests/test_trust_boundaries.py -v

Result: 10 passed, 1 warning in 2.73 seconds.

## (3) Degraded evidence

### Healthy composed gateway response

Request:

    curl -i http://127.0.0.1:5000/dashboard \
      -H "Authorization: Bearer $TOKEN"

With all three services running, the gateway returned HTTP 200 OK.

Verified JSON response:

    {
      "degraded": false,
      "missing": [],
      "recipes": [
        {
          "id": 1,
          "ingredients": "Flour, eggs, milk",
          "instructions": "Mix and cook",
          "is_public": true,
          "title": "Public Pancakes"
        },
        {
          "id": 2,
          "ingredients": "Secret ingredients",
          "instructions": "Mix and bake",
          "is_public": false,
          "title": "Secret Family Recipe"
        }
      ],
      "user": {
        "id": 1,
        "role": "user",
        "username": "microservice_owner"
      }
    }

### Recipes Service stopped

The Recipes Service on port 5002 was stopped while the Users Service and API Gateway remained running.

The Recipes Service health endpoint returned a connection refused error.

The same gateway request was repeated:

    curl -i http://127.0.0.1:5000/dashboard \
      -H "Authorization: Bearer $TOKEN"

Verified result: HTTP 200 OK.

    {
      "degraded": true,
      "missing": ["recipes"],
      "recipes": null,
      "user": {
        "id": 1,
        "role": "user",
        "username": "microservice_owner"
      }
    }

The gateway preserved the verified user information and explicitly identified recipes as unavailable.

Using null instead of an empty list distinguishes unavailable information from a successful response containing no recipes.

### Timeout configuration

DOWNSTREAM_TIMEOUT = 2.0 seconds.

The timeout applies to downstream HTTP connection and read operations. It is not an absolute deadline for the entire composed gateway request.

The stopped-service demonstration returned immediately because the connection was refused.

A separate automated test replaced the Recipes Service with a simulated service that delayed its response for 3.5 seconds.

Measured evidence:

- Configured timeout: 2.000 seconds.
- Simulated downstream delay: 3.500 seconds.
- Observed gateway response time: 2.026 seconds.
- HTTP status: 200.
- degraded: true.
- missing: ["recipes"].
- recipes: null.

### Additional failure behavior

| Scenario | Verified response |
|---|---|
| All services healthy | 200, complete dashboard |
| Recipes Service stopped | 200, degraded dashboard |
| Recipes Service exceeds read timeout | 200, degraded dashboard |
| Direct gateway recipes request during outage | 503 |
| Users Service unavailable | 503 |
| Recipes Service restored | 200, complete dashboard |
| Missing or invalid dashboard JWT | 401 |

The Users Service is an essential dependency because authenticated dashboard responses require verified user identity.

Automated failure verification:

    python -m pytest integration_tests/test_degraded_response.py -v -s

Result: 7 passed, 1 warning in 6.46 seconds.

## (4) Contract check

All 18 original acceptance criteria passed through the API Gateway on port 5000.

### Registration

| Acceptance criterion | Result |
|---|---|
| Duplicate username returns 409 | PASS |
| Missing username returns 400 | PASS |
| Missing or invalid email returns 400 | PASS |
| Invalid password length returns 400 | PASS |
| Failed registration creates no user | PASS |

Registration: 5/5 passed.

### Login

| Acceptance criterion | Result |
|---|---|
| Valid credentials return username and JWT | PASS |
| Incorrect password returns 401 | PASS |
| Unknown username returns 401 | PASS |
| Missing username returns 400 | PASS |
| Missing password returns 400 | PASS |
| Failed login does not issue JWT | PASS |

Login: 6/6 passed.

### Protected access

| Acceptance criterion | Result |
|---|---|
| Anonymous users see public recipes only | PASS |
| Invalid JWT permits public recipes only | PASS |
| Regular users see public and owned private recipes | PASS |
| Administrators see all recipes | PASS |
| Unauthenticated PATCH returns 401 | PASS |
| Nonowner PATCH returns 403 | PASS |
| Owner and administrator PATCH return 200 | PASS |

Protected access: 7/7 passed.

### Intentional response differences

- The root endpoint identifies the API Gateway.
- New health endpoints support service monitoring.
- The dashboard endpoint composes user and recipe information.
- Recipes dependency failures produce a marked partial dashboard.
- Direct downstream failures return HTTP 503.
- Internal authentication failures return HTTP 403.
- Microservice JWTs require issuer and audience claims.
- Older monolithic JWTs are rejected by the new services.
- Microservice recipe responses do not use the original X-Cache HIT, MISS or BYPASS headers.
- Recipe GET responses use Cache-Control: no-store.

### Automated test results

| Test suite | Passed | Failed | Duration |
|---|---:|---:|---|
| Gateway acceptance contract | 18 | 0 | 4.01s |
| Trust boundaries | 10 | 0 | 2.73s |
| Failure and recovery | 7 | 0 | 6.46s |
| Combined integration suite | 35 | 0 | 12.72s |
| Original regression suite | 55 | 0 | 58.59s |

Total unique automated tests: 90.
Total passed: 90.
Total failed: 0.

The combined integration suite repeats the 35 individual integration tests and is not counted as additional tests.

Reproduction commands:

    python -m pytest tests/ -v
    python -m pytest integration_tests/ -v

Integration tests start real HTTP services on ports 5000, 5001 and 5002 using temporary SQLite databases.

Existing demonstration services must be stopped before running the integration tests.

Rate limiting is intentionally disabled in the isolated microservice test environment. It remains enabled by default during normal operation.

### Database isolation

SHA-256 fingerprints were recorded before testing and verified after testing.

Final results:

- recipes.db: OK
- microservices-data/users.db: OK
- microservices-data/recipes.db: OK

All three existing database files remained unchanged.

Temporary test services shut down automatically, and no processes remained listening on the three ports.

## (5) Next frontier

### Cross-service logging and correlation IDs

The system does not currently provide structured, correlated logging across all three services.

I would implement request correlation at the API Gateway.

The gateway would generate a unique request ID for each incoming request and propagate it to the Users Service and Recipes Service using an X-Request-ID header.

Each service would include that identifier in structured logs alongside its service name, endpoint, HTTP status, request duration and downstream failure information.

This would allow a single request to be traced across all three services, particularly during timeout, authentication, authorization and recovery scenarios.

Sensitive credentials, JWTs, passwords and internal service tokens would never be included in those logs.

This capability would improve troubleshooting and observability without changing service ownership or authentication boundaries.

## Known limitations

- Services currently run locally using Flask development servers.
- Production TLS and deployment infrastructure are not implemented.
- Service addresses are configured directly rather than discovered.
- Automatic retries and message queues are not implemented.
- Cross-service structured logging is not yet implemented.
- Separate databases do not provide cross-service foreign keys.
- Rate limiting is in-memory and is not distributed.
- Requests forwarded by the gateway share its loopback IP for downstream IP-based rate limiting.
- The local Python 3.9.6 environment produces an urllib3 LibreSSL compatibility warning.
- The warning did not prevent any of the 90 tests from passing.
- A supported Python and OpenSSL environment is recommended before production deployment.

## Final verification

- Original regression tests: 55/55 passed.
- Microservice integration tests: 35/35 passed.
- Total unique automated tests: 90/90 passed.
- Original acceptance criteria: 18/18 passed.
- Database fingerprints: 3/3 unchanged.
- Dependency check: No broken requirements found.
- Git whitespace check: Passed.
- Secret files and microservice databases: Git ignored.
- Automatic test service cleanup: Passed.
