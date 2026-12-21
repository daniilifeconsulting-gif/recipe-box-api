# Async Views and Their Limits

## Overview

This change introduces an asynchronous Flask endpoint that
uses request-local concurrency to reduce individual request
latency while documenting the limitations of blocking
operations and traditional worker-based servers.

## 1. Async Endpoint

- Blueprint: recipes_bp
- File: app/routes/recipes.py
- Endpoint: GET /recipes/nutrition
- Dependencies: flask[async] and httpx
- Configuration: SLOW_SERVICE_BASE_URL

The endpoint retrieves nutrition information for three
ingredients from a deliberately slow HTTP service.

```python
@recipes_bp.get("/nutrition")
async def get_recipe_nutrition():
    base_url = current_app.config["SLOW_SERVICE_BASE_URL"].rstrip("/")

    urls = [
        f"{base_url}/nutrition/eggs",
        f"{base_url}/nutrition/tomatoes",
        f"{base_url}/nutrition/chicken",
    ]

    async with httpx.AsyncClient() as client:
        responses = await asyncio.gather(
            *(client.get(url) for url in urls)
        )

    for response in responses:
        response.raise_for_status()

    return jsonify({
        "eggs": responses[0].json(),
        "tomatoes": responses[1].json(),
        "chicken": responses[2].json(),
    })
```

### Implementation Decisions

- Read the external service URL from application configuration.
- Use one AsyncClient to manage HTTP connections.
- Execute independent HTTP requests concurrently with gather().
- Validate upstream HTTP response statuses.
- Combine all three JSON responses into one response.
- Enable Flask async support through requirements.txt.

This demonstrates request-local asynchronous concurrency.

## 2. Measurement Method

Measurements were collected on December 21, 2026, using
Python 3.9.6 and local Flask development servers.

- Recipe Box API: port 5000
- Slow nutrition service: port 5001
- Simulated nutrition service delay: 1 second per request

```bash
curl -sS \
  -w '\n\nHTTP Status: %{http_code}\nConnection Time: %{time_connect}s\nTime to First Byte: %{time_starttransfer}s\nTotal Time: %{time_total}s\n' \
  http://127.0.0.1:5000/recipes/nutrition
```

## 3. Performance Results

| Experiment | HTTP Status | Total Time |
|---|---:|---:|
| Single synchronous HTTP request | 200 | 1.048000 s |
| Three sequential synchronous requests | 200 | 3.083000 s |
| Three concurrent async lab requests | 200 | 1.020153 s |
| Original async Flask endpoint | 200 | 1.090756 s |
| Async Flask with blocking ORM query | 200 | 1.103542 s |
| Async Flask after ORM removal | 200 | 1.091652 s |

### Detailed Flask Measurements

| Metric | Original | With ORM | After Removal |
|---|---:|---:|---:|
| Connection time | 0.001821 s | 0.002815 s | 0.001951 s |
| Time to first byte | 1.090608 s | 1.103402 s | 1.091526 s |
| Total time | 1.090756 s | 1.103542 s | 1.091652 s |
| Successful responses | 3/3 | 3/3 | 3/3 |

All three Flask measurements returned HTTP 200 and
successfully retrieved eggs, tomatoes, and chicken.

The original async endpoint completed in approximately
the same time as one slow HTTP request instead of three.

Compared with the earlier sequential synchronous benchmark,
the original async Flask endpoint achieved approximately
2.83x speedup and a 64.62% reduction in elapsed time.

These comparisons are illustrative because the earlier
lab measurements and curl measurements have different
timing boundaries.

## 4. Blocking ORM Experiment

A temporary synchronous SQLAlchemy query was inserted
before the concurrent HTTP section.

```python
recipe_count = db.session.query(Recipe).count()
print(f"Synchronous ORM recipe count: {recipe_count}", flush=True)
```

Server output confirmed the query executed:

```text
Synchronous ORM recipe count: 7
GET /recipes/nutrition HTTP/1.1 200
```

The synchronous query blocked the event loop until it
completed. However, because it ran before asyncio.gather(),
the three HTTP requests could still overlap afterward.

Observed timing differences:

- Original to blocking: +12.786 milliseconds.
- Percentage increase: approximately 1.17%.
- Blocking to final: -11.890 milliseconds.
- Original to final: +0.896 milliseconds.

The final measurement returned close to the original
baseline after removing the temporary query.

Only one measurement was collected per Flask condition.
The ORM query was not independently timed, so the entire
observed difference cannot be attributed to the query.

## 5. Event Loop Blocking Rule

Any synchronous blocking operation executed on the event
loop thread pauses other overlapping work on that loop
until the operation finishes.

Blocking operations that execute before or after the
concurrent async section do not interrupt that section's
overlap, but they add serialized delay to the request.

Slow or unpredictable blocking operations should be
isolated appropriately or replaced with async-compatible
alternatives where practical.

## 6. Server-Level Limitations

Async improves individual request latency by overlapping
independent I/O operations.

Under Flask's traditional WSGI execution model, each
incoming request still occupies a worker until completion.

Async does not automatically:

- Increase the number of available server workers.
- Remove process or thread limits.
- Eliminate CPU, memory, or database connection constraints.
- Convert synchronous ORM operations into async operations.
- Make CPU-intensive Python operations run in parallel.

Shorter request durations may improve throughput by
freeing workers sooner, but server-wide capacity must
be measured independently.

## 7. Current Limitations and Future Improvements

- No custom application-level timeout policy in this view.
- HTTPX default timeouts remain in effect.
- No graceful partial-result handling in this endpoint.
- Upstream failures may cause the entire request to fail.
- No retries or circuit breaker.
- No production load or throughput testing.
- Nutrition responses contain simulated demonstration data.

Future improvements could include configurable timeouts,
structured upstream error handling, graceful partial
results, connection limits, and production load testing.

## Conclusion

Async is most useful when independent I/O operations can
overlap within a request. It is not a replacement for
proper server capacity planning, database performance,
error handling, or resource management.

The temporary blocking ORM query was removed after the
experiment, restoring the original async endpoint.

## 8. Regression Verification

Command:

    python -m pytest tests/ -v

Result: 71 tests passed.

The existing regression suite passed after implementing
the async Flask endpoint and removing the temporary
blocking ORM query.

The nutrition endpoint was verified separately through
manual HTTP requests and timing experiments.
