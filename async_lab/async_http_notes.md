# Async + httpx Notes

## Mental Model

Async does not make the remote service faster.
It makes waiting more efficient.

- While one request waits on network I/O, the event
  loop can execute other ready tasks.
- asyncio.gather() allows independent HTTP requests
  to execute concurrently.
- Timeouts limit waiting and allow applications to
  return partial results instead of hanging.
- Async concurrency is particularly useful for
  independent I/O-bound workloads.

---

## 1. Basic Async HTTP with httpx

```python
import asyncio
import httpx


async def fetch_one(
    client: httpx.AsyncClient,
    url: str,
) -> dict:
    response = await client.get(url)
    response.raise_for_status()
    return response.json()


async def main():
    async with httpx.AsyncClient() as client:
        data = await fetch_one(
            client,
            "http://127.0.0.1:5001/health",
        )
        print(data)


if __name__ == "__main__":
    asyncio.run(main())
```

### Key Points

- Reuse a single AsyncClient.
- Await asynchronous HTTP calls.
- Use raise_for_status() to detect unsuccessful HTTP
  responses before processing their data.
- Use an async context manager to close the client
  and release its resources.

The literal URL above is for demonstration only.
Application scripts should obtain service addresses
from configuration.

---

## 2. Concurrent HTTP with asyncio.gather

```python
async def fetch_many(
    client: httpx.AsyncClient,
    urls: list[str],
) -> list[dict]:
    coros = [
        fetch_one(client, url)
        for url in urls
    ]

    results = await asyncio.gather(*coros)

    return results
```

### Key Points

- Coroutine objects are created before awaiting gather.
- asyncio.gather() schedules the coroutines concurrently.
- Independent network waiting periods can overlap.
- Results are returned in their original input order.
- Completion order may differ from result order.
- results[i] corresponds to urls[i].

### Measured Performance

| Execution model | Requests | Elapsed time |
|---|---:|---:|
| Synchronous sequential | 3 | 3.083 s |
| Threaded concurrent | 3 | 1.014065889 s |
| Async sequential | 3 | 3.045110166 s |
| Async concurrent | 3 | 1.020152584 s |

Concurrent async execution was approximately 2.98x
faster than sequential async execution.

The improvement came from overlapping I/O waiting,
not from making the remote service faster.

---

## 3. Bounded Waits with asyncio.wait_for

```python
TIMEOUT_SECONDS = 0.5


async def fetch_with_timeout(
    client: httpx.AsyncClient,
    url: str,
) -> dict:
    try:
        response = await asyncio.wait_for(
            client.get(url),
            timeout=TIMEOUT_SECONDS,
        )

        response.raise_for_status()

        return {
            "status": "success",
            "url": url,
            "data": response.json(),
        }

    except asyncio.TimeoutError:
        return {
            "status": "timeout",
            "url": url,
            "data": None,
        }
```

### What Happens When a Timeout Occurs?

1. asyncio.wait_for() schedules the awaitable and
   monitors the configured timeout.
2. If the timeout expires, it requests cancellation
   of the underlying operation.
3. It waits for cancellation to complete.
4. It raises asyncio.TimeoutError.
5. The exception handler returns a marked fallback.

### Important Distinctions

Not every exception is a timeout.

- asyncio.TimeoutError: The wait_for deadline expired.
- httpx.ConnectError: A connection could not be established.
- httpx.TimeoutException: An HTTPX-specific timeout.
- httpx.HTTPStatusError: An unsuccessful HTTP response
  detected by raise_for_status().

Only asyncio.TimeoutError is caught in this experiment.
Other exceptions are allowed to propagate.

The configured timeout is not an absolute wall-clock
guarantee because cancellation and cleanup can add time.

Cancelling the local HTTP operation does not guarantee
that the remote service stops processing the request.

No retries are introduced in this implementation.

---

## 4. Partial Results Under Concurrency

```python
async def fetch_many_with_timeouts(
    client: httpx.AsyncClient,
    urls: list[str],
) -> list[dict]:
    coros = [
        fetch_with_timeout(client, url)
        for url in urls
    ]

    results = await asyncio.gather(*coros)

    return results
```

### Summarizing Results

```python
def summarize(results: list[dict]) -> None:
    total = len(results)

    successes = sum(
        1 for r in results
        if r["status"] == "success"
    )

    timeouts = sum(
        1 for r in results
        if r["status"] == "timeout"
    )

    print(f"Total requests: {total}")
    print(f"Successful: {successes}")
    print(f"Timed out: {timeouts}")
```

### Key Points

- Each request handles its own expected timeout.
- Successful and timed-out requests return dictionaries
  with a consistent structure.
- Missing data is explicitly represented by None.
- The URL identifies which request produced each result.
- asyncio.gather() preserves input order.
- An expected timeout does not fail the entire batch.
- Unexpected exceptions may still propagate and prevent
  gather from returning its normal result list.

### Actual Mixed-Result Experiment

| Endpoint | Status |
|---|---|
| /nutrition/eggs | timeout |
| /health | success |
| /nutrition/tomatoes | timeout |

Total requests: 3
Successful: 1
Timed out: 2

Initial mixed-result wall-clock time: 0.731 seconds.

Configuration-driven wall-clock time: 0.728 seconds.

The health endpoint was intentionally selected because
it responds without the fixed one-second delay used
by every nutrition endpoint.

This demonstrates graceful partial results without
modifying the supplied slow service.

---

## 5. Choosing a Timeout

Timeout selection is an engineering design decision.

### Shorter Timeout

Advantages:

- Faster responses when requests are slow.
- Reduced waiting for delayed dependencies.
- More predictable response latency.

Disadvantages:

- More timeout results.
- Less complete data.
- Potential loss of otherwise successful responses.

### Longer Timeout

Advantages:

- More opportunities for slow requests to complete.
- Potentially more complete data.

Disadvantages:

- Increased waiting.
- Higher potential response latency.
- Slower worst-case responses.

### My Timeout Trade-Off

With TIMEOUT_SECONDS = 0.5 and a nutrition service
that normally takes approximately one second to respond,
I prioritize responsiveness over complete nutrition data.

I deliberately sacrifice nutrition results that would
have arrived after the 0.5-second deadline and return
clearly marked "status": "timeout" entries instead.

### Production Considerations

Choose timeout values based on:

- Measured service latency.
- Application response-time requirements.
- Importance of complete data.
- Dependency reliability.
- User experience.
- Connection and concurrency limits.
- Overall request latency budgets.

The 0.5-second timeout used in this lab is intentionally
aggressive and is not necessarily suitable for production.

---

## 6. Configuration-Driven Base URL

Service addresses should be centralized in configuration
rather than hard-coded throughout application scripts.

### Existing Configuration

Relevant excerpt from config.py:

```python
import os


class Config:
    SLOW_SERVICE_BASE_URL = os.environ.get(
        "SLOW_SERVICE_BASE_URL",
        "http://127.0.0.1:5001",
    )


class DevelopmentConfig(Config):
    DEBUG = True
```

The existing configuration also uses load_dotenv()
to support environment variables.

### Using Configuration in an Async Script

```python
from config import DevelopmentConfig


async def main():
    config = DevelopmentConfig()

    base_url = (
        config.SLOW_SERVICE_BASE_URL.rstrip("/")
    )

    urls = [
        f"{base_url}/nutrition/eggs",
        f"{base_url}/health",
        f"{base_url}/nutrition/tomatoes",
    ]

    async with httpx.AsyncClient() as client:
        results = await fetch_many_with_timeouts(
            client,
            urls,
        )

    for i, r in enumerate(results, start=1):
        print(
            f"Request {i}: "
            f"status={r['status']} | "
            f"url={r['url']}"
        )

    summarize(results)
```

### Benefits

- Centralized service configuration.
- Environment-specific service addresses.
- No hard-coded host or port in timeouts.py.
- Configuration changes without modifying request logic.
- Easier testing and deployment.
- Shared configuration inherited by environment classes.

### Verified Environment Override

```bash
SLOW_SERVICE_BASE_URL=http://localhost:9999 python -c 'from config import DevelopmentConfig; print(DevelopmentConfig().SLOW_SERVICE_BASE_URL)'
```

Actual output:

```text
http://localhost:9999
```

This verifies that the configured address can be
overridden through an environment variable.

---

## 7. Engineering Decision Rules

| Workload | Preferred starting point |
|---|---|
| Simple or dependent operations | Synchronous |
| Independent blocking I/O | Threading |
| Independent asynchronous I/O | asyncio |
| CPU-intensive Python operations | Multiprocessing |
| Slow external dependencies | Explicit timeouts |
| Optional external data | Graceful partial results |

These are starting points rather than absolute rules.
Measure actual workloads before choosing an execution
model or introducing additional complexity.

Security, authorization, correctness, and data
consistency remain more important than performance.

---

## Related Project Files

- async_lab/async_http.py
- async_lab/timeouts.py
- async_lab/TIMINGS.md
- async_lab/DECISION_RULE.md
- async_lab/async_notes.md
- async_lab/coroutines.py
- async_lab/event_loop.py
- async_lab/gather_demo.py
- config.py

## Environment

- Python: 3.9.6
- HTTP client: httpx 0.28.1
- Project: recipe-box-api
- Branch: be105-microservices
- Course: BE105
- Date: December 21, 2026

## Conclusion

Asynchronous HTTP programming combines efficient
I/O waiting, concurrent execution, explicit timeout
handling, graceful partial results, and flexible
configuration.

The objective is not simply to make applications faster,
but to make them responsive, reliable, maintainable,
and predictable when external dependencies are slow
or unavailable.