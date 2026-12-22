# Async Lab — Performance Timings

## Experiment 1: Synchronous Sequential Baseline

- Date: December 21, 2026
- Project: recipe-box-api
- Python version: 3.9.6
- HTTP client: httpx 0.28.1
- Command: `python sync_timing.py`
- Endpoint: `http://127.0.0.1:5001/nutrition/eggs`
- HTTP method: GET
- Execution method: Synchronous, sequential, blocking
- Timing method: `time.perf_counter()`

### Measured Results

| Requests | Total Elapsed (seconds) | Average per Request (seconds) | Successful Requests |
|----------|-------------------------|-------------------------------|---------------------|
| 1        | 1.048                   | 1.048                         | 1/1                 |
| 3        | 3.083                   | 1.028                         | 3/3                 |
| 5        | 5.103                   | 1.021                         | 5/5                 |

All nine requests returned HTTP 200 OK.

### Observations

The total elapsed time increased approximately linearly with
the number of sequential requests. Each request added roughly
one second because the current request must finish before
the next request begins.

This demonstrates an I/O-bound workload using blocking HTTP
requests, where network and server waiting times accumulate.

### Purpose of the Baseline

Recording these measurements before introducing concurrent
execution provides a reference point for comparing performance.

The baseline allows me to calculate actual performance
improvements, identify regressions, and determine whether
overlapping I/O waiting reduces total execution time.

## Experiment 2: Threaded Concurrent I/O Requests

- Date: December 21, 2026
- Command: `python threaded_timing.py`
- Endpoint: `http://127.0.0.1:5001/nutrition/eggs`
- HTTP method: GET
- Execution method: Concurrent execution using threading.Thread
- HTTP client: Shared httpx.Client
- Number of threads: 3
- Requests per run: 3
- Number of runs: 3
- Timing method: `time.perf_counter()`

### Measured Results

| Run | Requests | Total Elapsed (seconds) | Status Codes |
|-----|----------|-------------------------|--------------|
| 1   | 3        | 1.017282625             | 200, 200, 200 |
| 2   | 3        | 1.012853417             | 200, 200, 200 |
| 3   | 3        | 1.0120616249999999      | 200, 200, 200 |

All nine threaded requests returned HTTP 200 OK.

### Performance Comparison

| Metric | Result |
|--------|--------|
| Sequential baseline (3 requests) | 3.083 seconds |
| Average threaded execution time | 1.014065889 seconds |
| Average time saved | 2.068934111 seconds |
| Elapsed time reduction | 67.11% |
| Speedup multiplier | 3.04x |
| Threaded request success rate | 100% |

### Observations

All three threads were started before any thread was joined.
This allowed the HTTP requests to overlap their I/O waiting
periods instead of executing sequentially.

The individual requests did not necessarily become faster.
Instead, their waiting periods occurred concurrently, reducing
the total elapsed time from approximately three seconds to
approximately one second.

The HTTP client was closed after all threads completed and
after the elapsed time was measured.

### Experimental Limitation

The synchronous script uses individual httpx.get() calls,
while the threaded script uses a shared httpx.Client.

Some performance improvement may result from reduced client
setup overhead. However, the observed timing is consistent
with overlapping the slow service's I/O waiting periods.

| Execution model | Requests | Elapsed time | Speedup vs. synchronous |
|---|---:|---:|---:|
| Synchronous sequential | 3 | 3.083000000 s | 1.00x |
| Threaded concurrent (3-run average) | 3 | 1.014065889 s | 3.04x |
| Async sequential | 3 | 3.045110166 s | 1.01x |
| Async concurrent | 3 | 1.020152584 s | 3.02x |

Concurrent async execution was approximately 2.98x faster than
sequential async execution for the same three HTTP requests.

Both threaded and asynchronous concurrency produced substantial
improvements over sequential execution for this I/O-bound workload.

The CPU-bound experiment is documented separately because it measures
a different workload and cannot be directly compared with HTTP timings.


## Experiment 3: CPU-Bound Workload and the GIL

- Date: December 21, 2026
- Command: `python cpu_timing.py`
- Python version: CPython 3.9.6
- Function: `count_up_to(n)`
- Workload: Pure Python integer counting
- Iterations per call: 20,000,000
- Calls per execution method: 3
- Total iterations per execution method: 60,000,000
- Timing method: `time.perf_counter()`

### Workload Calibration

| Iterations | Elapsed Time (seconds) |
|------------|------------------------|
| 10,000,000 | 0.204874250 |
| 20,000,000 | 0.371964791 |
| 20,000,000 | 0.367832667 |
| 20,000,000 | 0.381788125 |

Average single-call time: 0.373861861 seconds.

The workload of 20,000,000 iterations was selected because
it consistently met the target duration of 0.3–1.0 seconds.

### Original Sequential CPU Baseline

| Run | Total Elapsed (seconds) | Validation |
|-----|-------------------------|------------|
| 1   | 1.122347542 | Passed |
| 2   | 1.138980000 | Passed |
| 3   | 1.136884792 | Passed |

Average sequential execution time: 1.132737445 seconds.

### Paired Sequential and Threaded CPU Measurements

| Run | Sequential (seconds) | Threaded (seconds) | Validation |
|-----|----------------------|--------------------|------------|
| 1   | 1.210597167 | 1.113840125 | Passed |
| 2   | 1.209330958 | 1.111637375 | Passed |
| 3   | 1.204234459 | 1.104804042 | Passed |

All sequential and threaded calculations returned the
expected value of 20,000,000.

### Performance Comparison

| Metric | Result |
|--------|--------|
| Original sequential average | 1.132737445 seconds |
| Paired sequential average | 1.208054195 seconds |
| Threaded average | 1.110093847 seconds |
| Speedup against original baseline | 1.0204x |
| Time reduction against original baseline | 2.00% |
| Speedup against paired baseline | 1.0882x |
| Time reduction against paired baseline | 8.11% |
| Validation success rate | 100% |

### Observations

Threading produced a small measured improvement for this
CPU-bound workload, but nothing comparable to the 3.04x
speedup observed in the I/O-bound experiment.

The GIL in CPython 3.9.6 prevents multiple threads within
the same process from executing Python bytecode simultaneously.

Unlike the HTTP workload, the counting function has no
significant I/O waiting periods to overlap.

Separate processes could theoretically provide CPU parallelism
by utilizing multiple CPU cores, but multiprocessing has not
been measured in this experiment.

### Experimental Limitations

The sequential experiment always executes before the threaded
experiment in the paired benchmark.

CPU frequency, background activity, interpreter behavior,
thread scheduling, and execution order may influence results.

The small measured improvement cannot conclusively be
attributed to threading itself.

### Conclusion

Threads provided substantial benefits for the I/O-bound
workload but limited benefits for the pure Python CPU-bound
workload.

These findings support choosing execution models based on
the characteristics of the workload rather than assuming
that concurrency always improves performance.

See `async_lab/DECISION_RULE.md` for the draft execution
model decision rule.


## Experiment 4: Sequential and Concurrent Async HTTP Requests

### Environment and Workload

- Date: December 21, 2026
- Machine: Same local Mac used for previous experiments
- Project: recipe-box-api
- Python: 3.9.6
- HTTP client: httpx 0.28.1
- Script: async_lab/async_http.py
- Command: python -m async_lab.async_http
- Service: Local slow-service on port 5001
- Endpoint: http://127.0.0.1:5001/nutrition/eggs
- HTTP method: GET
- Number of requests: 3 per experiment
- Server-reported delay: 1.0 second per request
- Timing method: time.perf_counter()
- Client management: One shared httpx.AsyncClient per experiment

Both experiments used the same machine, endpoint, request count,
HTTP client, and response-processing requirements. The primary
difference was the execution model.

### Experiment 4A: Sequential Async HTTP

Implementation:

```python
for i, url in enumerate(URLS, start=1):
    response = await client.get(url)
```

Each request was awaited individually before the next request began.

Results:

| Metric | Result |
|---|---:|
| Total requests | 3 |
| Successful responses | 3 of 3 |
| HTTP status codes | 200, 200, 200 |
| Total elapsed time | 3.045110166 s |
| Average elapsed time per request | 1.015036722 s |
| Observed errors | 0 |

All three responses contained the expected nutrition data for eggs.

Although the HTTP client was asynchronous, the requests executed
sequentially because each await completed before the next loop
iteration began.

### Experiment 4B: Concurrent Async HTTP

Implementation:

```python
coros = [client.get(url) for url in URLS]
responses = await asyncio.gather(*coros)
```

All three coroutine objects were created before awaiting gather.
Asyncio scheduled them concurrently, allowing their independent
network waiting periods to overlap.

Results:

| Metric | Result |
|---|---:|
| Total requests | 3 |
| Successful responses | 3 of 3 |
| HTTP status codes | 200, 200, 200 |
| Total elapsed time | 1.020152584 s |
| Observed errors | 0 |

All three responses contained the same nutrition data as the
sequential experiment.

### Performance Comparison

| Execution model | Requests | Elapsed time | Relative speedup |
|---|---:|---:|---:|
| Sequential async | 3 | 3.045110166 s | 1.00x |
| Concurrent async | 3 | 1.020152584 s | 2.98x |

- Absolute time saved: 2.024957582 seconds
- Elapsed time reduction: approximately 66.50%
- Concurrent speedup: approximately 2.98x

### Observations

Using an asynchronous HTTP client alone did not significantly
reduce execution time compared with synchronous sequential requests.

The performance improvement occurred when independent HTTP requests
were scheduled concurrently using asyncio.gather().

Instead of accumulating approximately three seconds of network
waiting, the concurrent requests completed in approximately one
second because their waiting periods overlapped.

The results support using asynchronous concurrency for independent,
I/O-bound workloads where reducing total wall-clock latency matters.

### Benchmark Limitations

- Each async execution model was measured once.
- Both async experiments excluded client initialization and cleanup
  from the timed section.
- Response parsing and printing were included in the timed section.
- The service ran locally with a controlled artificial delay.
- Production network conditions, connection limits, server capacity,
  rate limits, and workload dependencies may affect performance.
- The threaded benchmark was averaged across three runs, so the small
  difference between threaded and async concurrent timings is not
  sufficient to establish which execution model is faster.
## Experiment 5: Async HTTP Timeouts and Partial Results

### Environment and Methodology

- Date: December 21, 2026
- Project: recipe-box-api
- Python: 3.9.6
- HTTP client: httpx 0.28.1
- Script: async_lab/timeouts.py
- Command: `time python -m async_lab.timeouts`
- Configured timeout: `TIMEOUT_SECONDS = 0.5`
- Normal nutrition service delay: 1.0 second
- Timeout mechanism: asyncio.wait_for()
- Concurrent execution: asyncio.gather()
- HTTP client management: One shared httpx.AsyncClient
- Retries: None

### Measured Results

| Experiment | Requests | Success | Timeout | Connection errors | Wall-clock time |
|---|---:|---:|---:|---:|---:|
| Single request, unhandled timeout | 1 | 0 | 1 | 0 | 0.759 s |
| Single request, service stopped | 1 | 0 | 0 | 1 | 0.220 s |
| Concurrent nutrition requests, run 1 | 3 | 0 | 3 | 0 | 0.740 s |
| Concurrent nutrition requests, run 2 | 3 | 0 | 3 | 0 | 0.723 s |
| Concurrent mixed endpoints | 3 | 1 | 2 | 0 | 0.731 s |
| Concurrent mixed endpoints, config-driven | 3 | 1 | 2 | 0 | 0.728 s |

### Exception Behavior

When the service was running, asyncio.wait_for() cancelled
the underlying HTTP operation after the configured timeout
and raised asyncio.TimeoutError.

When the service was stopped, the connection attempt failed
before the timeout expired and raised httpx.ConnectError.

These are different failure conditions and should not be
treated as interchangeable exceptions.

### Graceful Partial Results

The fetch_with_timeout() function catches only
asyncio.TimeoutError and returns a result dictionary
containing:

- status: "success" or "timeout"
- url: the requested endpoint
- data: parsed JSON on success or None on timeout

Other exceptions are allowed to propagate.

The fetch_many_with_timeouts() function uses asyncio.gather()
to execute independent requests concurrently and return
their results in the original input order.

### Mixed-Result Experiment

| Endpoint | Result |
|---|---|
| /nutrition/eggs | timeout |
| /health | success |
| /nutrition/tomatoes | timeout |

Total requests: 3
Successful requests: 1
Timed-out requests: 2
Wall-clock time: 0.731 seconds

Every nutrition endpoint uses a fixed one-second delay.
The intentionally fast health endpoint was included to
demonstrate mixed results without modifying the supplied
slow service.

All three result dictionaries were returned without an
unhandled exception.

### Configuration-Driven Service Address

The slow-service address is defined through
SLOW_SERVICE_BASE_URL in the existing Config class.

The setting supports an environment variable override
and defaults to the local slow-service address.

The timeout script imports DevelopmentConfig and reads
the inherited configuration value inside main(), rather
than hard-coding the host and port in the script.

### Configuration Verification

The SLOW_SERVICE_BASE_URL environment variable override
was successfully verified using http://localhost:9999.

The subsequent normal execution used the configured local
service address and returned one successful result and
two marked timeout results in 0.728 seconds.

No unhandled exceptions occurred.

### Timeout Selection and Trade-Off

By choosing a 0.5-second timeout, I prioritize faster,
more predictable batch responses over complete nutrition
data, deliberately sacrificing results that would have
arrived between 0.5 seconds and the service's normal
one-second response time and returning clearly marked
"status": "timeout" entries instead.

A shorter timeout improves responsiveness but increases
the likelihood of incomplete results. A longer timeout
allows more requests to complete but increases potential
waiting time.

Production timeout values should be selected using
measured service latency, application requirements,
and the importance of complete data.

### Benchmark Limitations

- Shell timings include Python startup, imports, HTTP
  client initialization, output processing, cancellation
  cleanup, and shutdown.
- The configured timeout is not an absolute wall-clock
  deadline because cancellation and cleanup may require
  additional time.
- Cancelling the local HTTP request does not guarantee
  that the remote service stops processing it.
- The supplied service uses a fixed artificial delay
  rather than realistic production latency distributions.
- The successful mixed-result request was a health check,
  not a nutrition lookup.
- The 0.5-second timeout is intentionally aggressive for
  demonstrating timeout behavior.

### Conclusion

Concurrent execution combined with individual timeout
handling allows successful results to remain available
even when other requests exceed their deadlines.

This approach provides graceful degradation instead
of allowing an expected timeout to fail the entire batch.

No retries were introduced.
---

## Experiment 6: Async Flask Views and Blocking ORM Operations

Date: December 21, 2026

### Objective

Measure request-local asynchronous concurrency inside a
real Flask endpoint and examine the impact of synchronous
database operations on the event loop.

### Environment

- Python 3.9.6
- Flask with async support enabled
- HTTPX AsyncClient
- SQLAlchemy synchronous ORM
- Recipe Box API: port 5000
- Slow nutrition service: port 5001
- Simulated service delay: 1 second per nutrition request

### Endpoint

GET /recipes/nutrition

Three independent HTTP requests for eggs, tomatoes, and
chicken are executed concurrently using asyncio.gather().

### Measurement Command

```bash
curl -sS \
  -w '\n\nHTTP Status: %{http_code}\nConnection Time: %{time_connect}s\nTime to First Byte: %{time_starttransfer}s\nTotal Time: %{time_total}s\n' \
  http://127.0.0.1:5000/recipes/nutrition
```

### Results

| Condition | HTTP Status | Connection Time | Time to First Byte | Total Time |
|---|---:|---:|---:|---:|
| Original async view | 200 | 0.001821 s | 1.090608 s | 1.090756 s |
| With blocking ORM query | 200 | 0.002815 s | 1.103402 s | 1.103542 s |
| After ORM removal | 200 | 0.001951 s | 1.091526 s | 1.091652 s |

All three conditions returned all three nutrition responses.

### Blocking ORM Experiment

The following temporary synchronous query was placed before
the concurrent HTTP section:

```python
recipe_count = db.session.query(Recipe).count()
print(f"Synchronous ORM recipe count: {recipe_count}", flush=True)
```

The server confirmed that the database contained 7 recipes.

### Timing Differences

- Original to blocking: +0.012786 s (12.786 ms).
- Percentage increase: approximately 1.17%.
- Blocking to final: -0.011890 s (11.890 ms).
- Original to final: +0.000896 s (0.896 ms).
- Final deviation from original: approximately 0.082%.

### Interpretation

The three HTTP requests overlap, allowing the endpoint to
complete in approximately the duration of one slow request.

The synchronous ORM query blocks the event loop while it
executes. Because it runs before asyncio.gather(), it does
not interrupt the overlap of the three HTTP requests.

Removing the temporary query restored response time close
to the original baseline.

### Limitations

Only one measurement was collected for each Flask condition.
The ORM query was not timed independently. Timing differences
may include normal runtime, connection, and logging overhead.

Earlier lab benchmarks and curl measurements have different
timing boundaries and are not strictly equivalent.

These experiments measure individual request latency, not
production throughput or maximum server concurrency.

### Conclusion

Async reduces individual request latency when independent
I/O operations overlap. Blocking operations remain blocking
even inside async functions.

Under Flask's WSGI model, each request still occupies a
worker until completion.

The temporary ORM query was removed after the experiment.

See async_views_notes.md for the complete portfolio write-up.

---

## Experiment 7: Sequential vs. Concurrent Async Flask Endpoint

Date: December 22, 2026

### Objective

Measure the same Flask endpoint before and after converting
sequential blocking HTTP requests into concurrent async
HTTP requests.

### Environment

- Python 3.9.6
- Flask
- HTTPX
- Recipe Box API: port 5000
- Slow nutrition service: port 5001
- Simulated service delay: 1 second per nutrition request

### Endpoint

GET /recipes/nutrition/compare

The endpoint retrieves nutrition information for eggs,
tomatoes, and chicken and combines their responses into
a single JSON structure.

### Phase 1: Sequential Implementation

```python
@recipes_bp.get("/nutrition/compare")
def compare_recipe_nutrition():
    base_url = current_app.config["SLOW_SERVICE_BASE_URL"].rstrip("/")

    urls = [
        f"{base_url}/nutrition/eggs",
        f"{base_url}/nutrition/tomatoes",
        f"{base_url}/nutrition/chicken",
    ]

    with httpx.Client() as client:
        responses = []

        for url in urls:
            response = client.get(url)
            response.raise_for_status()
            responses.append(response)

    return jsonify({
        "eggs": responses[0].json(),
        "tomatoes": responses[1].json(),
        "chicken": responses[2].json(),
    })
```

### Measurement Command

```bash
curl -sS \
  -w '\n\nHTTP Status: %{http_code}\nTotal Time: %{time_total}s\n' \
  http://127.0.0.1:5000/recipes/nutrition/compare
```

### Sequential Baseline Results

| Run | Total Time |
|---|---:|
| 1 | 3.102475 s |
| 2 | 3.041722 s |
| 3 | 3.034138 s |
| 4 | 3.055245 s |
| Average | 3.058395 s |
| Minimum | 3.034138 s |
| Maximum | 3.102475 s |

Timing range: 0.068337 seconds.

Average overhead above the theoretical three-second
service delay: 0.058395 seconds.

The fourth measurement explicitly verified HTTP 200
and complete JSON responses for all three ingredients.

### Interpretation

The synchronous implementation executes three independent
HTTP requests sequentially. Each request must finish
before the next request begins.

The average response time of 3.058395 seconds is consistent
with three one-second service delays plus application,
HTTP, and runtime overhead.

### Limitations

These are local development measurements rather than
production load tests. Four measurements provide a
preliminary latency baseline but do not establish
server-wide throughput or scalability.

### Phase 2: Concurrent Async Implementation

The same endpoint was refactored into an asynchronous
Flask view using HTTPX AsyncClient and asyncio.gather().

All three independent HTTP requests are scheduled
concurrently rather than executed sequentially.

The endpoint path, ingredients, configuration, and
intended JSON response structure remain unchanged.

```python
@recipes_bp.get("/nutrition/compare")
async def compare_recipe_nutrition():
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

### Concurrent Async Measurement Command

```bash
for i in 1 2 3 4; do
  echo ""
  echo "===== Concurrent Async Run $i ====="
  curl -sS \
    -w '\n\nHTTP Status: %{http_code}\nTotal Time: %{time_total}s\n' \
    http://127.0.0.1:5000/recipes/nutrition/compare
done
```

### Concurrent Async Results

| Run | Total Time |
|---|---:|
| 1 | 1.094291 s |
| 2 | 1.024893 s |
| 3 | 1.024078 s |
| 4 | 1.027136 s |
| Average | 1.042600 s |
| Minimum | 1.024078 s |
| Maximum | 1.094291 s |

Timing range: 0.070213 seconds.

Average overhead above the theoretical one-second
concurrent service delay: approximately 0.042600 seconds.

### Before-and-After Comparison

| Metric | Sequential | Concurrent Async |
|---|---:|---:|
| Measurements | 4 | 4 |
| Average latency | 3.058395 s | 1.042600 s |
| Minimum latency | 3.034138 s | 1.024078 s |
| Maximum latency | 3.102475 s | 1.094291 s |
| Independent HTTP requests | 3 | 3 |
| Execution model | Sequential | Concurrent |

### Performance Calculations

Absolute latency reduction:

    3.058395 - 1.042600 = 2.015795 seconds

Percentage latency reduction:

    ((3.058395 - 1.042600) / 3.058395) * 100
    = approximately 65.91%

Speedup:

    3.058395 / 1.042600
    = approximately 2.93x

### Interpretation

The sequential implementation waits for each HTTP
request to finish before starting the next request.

The concurrent implementation allows the three
independent I/O operations to overlap.

Instead of waiting approximately three seconds for
three separate service delays, the endpoint completes
in approximately one second plus runtime overhead.

asyncio.gather() preserves input ordering in its
returned results, even if individual requests
complete in a different order.

The measured improvement is consistent with the
expected behavior of concurrent asynchronous I/O.

### Engineering Trade-offs

Concurrent async is appropriate because the three
HTTP requests are independent and I/O-bound.

The implementation introduces additional considerations:

- Upstream service capacity and rate limits.
- HTTP connection limits.
- Timeout and cancellation handling.
- Partial failures and upstream HTTP errors.
- Avoiding blocking operations inside async views.

Under Flask's WSGI execution model, each incoming
request still occupies a worker until completion.

Reducing individual request latency does not
automatically increase the number of available workers.

### Measurement Limitations

Both implementations were measured locally using
curl's total wall-clock request time.

Only four measurements were collected per implementation.

These measurements demonstrate individual request
latency improvements, not production throughput
or maximum server concurrency.

The concurrent timing values were recorded, but
HTTP status and response equivalence require separate
verification before final regression approval.

### Conclusion

Refactoring the endpoint from sequential blocking
HTTP requests to concurrent asynchronous requests
reduced average latency from 3.058395 seconds to
1.042600 seconds.

This represents:

- Approximately 65.91% lower average latency.
- Approximately 2.93x speedup.
- Approximately 2.015795 seconds saved per request.

The experiment demonstrates the practical benefits
of asynchronous programming for independent,
I/O-bound operations in a Flask API.

Sequential baseline commit: 09336d0.

Final response verification and regression testing completed. See Final Regression Verification below.

### Phase 3: Timeout and Graceful Fallback Handling

A two-second timeout was implemented independently
for each outbound nutrition request using
asyncio.wait_for().

Each ingredient is processed independently through
asyncio.gather(), allowing successful results to be
preserved when another request fails.

### Fallback Policy

Unavailable ingredients contain:

- ingredient: requested ingredient name
- unavailable: true
- source: reason for the fallback

Supported fallback sources:

- fallback_timeout
- fallback_connection_error
- fallback_http_error
- fallback_request_error
- fallback_invalid_response

No fabricated nutrition values are returned.

### Experiment A: Slow Service Running

Endpoint:

GET /recipes/nutrition/compare

Measurement command:

```bash
curl -sS \
  -w '\n\nHTTP Status: %{http_code}\nTotal Time: %{time_total}s\n' \
  http://127.0.0.1:5000/recipes/nutrition/compare
```

Observed results:

- HTTP status: 200
- Total response time: 1.097082 seconds
- Successful ingredients: 3
- Unavailable ingredients: 0

Actual JSON response:

```json
{
  "chicken": {
    "calories": 271,
    "carbs_g": 4.4,
    "fat_g": 9.8,
    "ingredient": "chicken",
    "per": "100 g",
    "protein_g": 5.1,
    "took_seconds": 1.0
  },
  "eggs": {
    "calories": 155,
    "carbs_g": 1.1,
    "fat_g": 11.0,
    "ingredient": "eggs",
    "per": "100 g",
    "protein_g": 13.0,
    "took_seconds": 1.0
  },
  "tomatoes": {
    "calories": 18,
    "carbs_g": 3.9,
    "fat_g": 0.2,
    "ingredient": "tomatoes",
    "per": "100 g",
    "protein_g": 0.9,
    "took_seconds": 1.0
  }
}
```

Result: PASS.

All three ingredients returned complete nutrition
data within the configured timeout.

### Experiment B: Slow Service Stopped

The upstream service on port 5001 was stopped
while the Recipe Box API remained running.

Availability verification:

```bash
curl -i http://127.0.0.1:5001/health
```

Observed output:

    curl: (7) Failed to connect to 127.0.0.1 port 5001
    after 2 ms: Couldn't connect to server

The same nutrition comparison request was repeated.

Observed results:

- HTTP status: 200
- Total response time: 0.016765 seconds
- Successful ingredients: 0
- Unavailable ingredients: 3

Actual JSON response:

```json
{
  "chicken": {
    "ingredient": "chicken",
    "source": "fallback_connection_error",
    "unavailable": true
  },
  "eggs": {
    "ingredient": "eggs",
    "source": "fallback_connection_error",
    "unavailable": true
  },
  "tomatoes": {
    "ingredient": "tomatoes",
    "source": "fallback_connection_error",
    "unavailable": true
  }
}
```

Result: PASS.

The API remained responsive despite complete upstream
service unavailability. Every unavailable ingredient
was clearly identified without fabricated values.

### Resilience Results Summary

| Condition | HTTP Status | Total Time | Successful | Fallbacks |
|---|---:|---:|---:|---:|
| Service running | 200 | 1.097082 s | 3 | 0 |
| Service stopped | 200 | 0.016765 s | 0 | 3 |
| Controlled timeout | 200 | 2.018278 s | 2 | 1 |

### HTTP Response Design

HTTP 200 indicates that the API successfully generated
the requested comparison response, including any
explicitly marked unavailable ingredients.

Clients must inspect the unavailable and source fields
to determine whether nutrition data is complete.

### Experiment C: Controlled Timeout and Partial Success

A temporary in-memory replacement of the slow-service
nutrition handler was used to introduce different delays
without modifying the original app.py source file.

Controlled upstream delays:

- Eggs: 1 second
- Tomatoes: 3 seconds
- Chicken: 1 second

The Recipe Box API retained its two-second timeout
per outbound ingredient request.

The same curl measurement command was used.

Observed results:

- HTTP status: 200
- Total response time: 2.018278 seconds
- Successful ingredients: 2
- Timeout fallbacks: 1
- Connection-error fallbacks: 0

Actual JSON response:

```json
{
  "chicken": {
    "calories": 271,
    "carbs_g": 4.4,
    "fat_g": 9.8,
    "ingredient": "chicken",
    "per": "100 g",
    "protein_g": 5.1,
    "took_seconds": 1.0
  },
  "eggs": {
    "calories": 155,
    "carbs_g": 1.1,
    "fat_g": 11.0,
    "ingredient": "eggs",
    "per": "100 g",
    "protein_g": 13.0,
    "took_seconds": 1.0
  },
  "tomatoes": {
    "ingredient": "tomatoes",
    "source": "fallback_timeout",
    "unavailable": true
  }
}
```

Result: PASS.

The tomato request exceeded its two-second timeout.
The API returned a clearly marked fallback for tomatoes
while preserving complete nutrition data for eggs
and chicken.

Total wall-clock latency exceeded the configured
timeout by 0.018278 seconds (18.278 milliseconds).

This confirms that the endpoint does not require every
outbound request to succeed before returning useful data.

### Timeout and Resilience Testing Limitations

Stopping the upstream service triggers a connection
failure rather than timeout expiration.

The controlled three-second tomato delay separately
verified actual timeout handling and partial success.

The timeout applies to each outbound request.
Overall endpoint latency can exceed the configured
timeout because of scheduling, cancellation, response
processing, and other application overhead.

Cancellation of the local HTTP request does not
guarantee cancellation of work on the upstream server.

Additional HTTP error, general request error, and
invalid JSON fallback branches have not yet been
independently tested.

These are local development experiments, not
production load or scalability tests.

### Execution-Model Justification

Synchronous execution is straightforward but requires
each independent HTTP request to finish before the
next request begins.

The measured sequential average was 3.058395 seconds.

Threading could also overlap these I/O-bound requests,
but it would introduce thread management and associated
resource overhead.

Async was selected because HTTPX provides an asynchronous
client, and the three independent requests can overlap
using asyncio.gather().

The measured concurrent average before resilience
handling was 1.042600 seconds, representing a 65.91%
latency reduction and approximately 2.93x speedup.

Async also supports independent timeout and cancellation
handling without requiring a separate application-managed
thread for each outbound request.

The endpoint remains subject to Flask's WSGI worker
limitations. These measurements demonstrate individual
request latency, not production throughput.



### Final Resilience Conclusion

All three manual resilience experiments passed:

- Normal operation returned all three nutrition results.
- Complete upstream unavailability returned three
  clearly marked connection-error fallbacks.
- A controlled timeout returned two successful results
  and one clearly marked timeout fallback.

The endpoint demonstrates concurrent asynchronous I/O,
independent request timeouts, graceful degradation,
and preservation of successful partial results.

No fabricated nutrition values were returned in any
observed fallback response.

### Final Regression Verification

Date: December 22, 2026

The original slow service was successfully restored
after the controlled timeout experiment.

Manual endpoint verification:

| Endpoint | HTTP status | Result |
|---|---:|---|
| GET / | 200 | Pass |
| GET /recipes | 200 | Pass |
| GET /recipes/nutrition | 200 | Pass |
| GET /recipes/nutrition/compare | 200 | Pass |
| GET /favorites (unauthenticated) | 401 | Pass |

Both nutrition endpoints returned complete nutrition
data following restoration of the original slow service.

The application regression suite passed twice:

- 89 passed in 63.16 seconds.
- 89 passed in 62.46 seconds.

The initial repository-wide test run encountered
integration-test setup errors because development
servers occupied required ports.

The integration test fixtures require:

- Port 5000: API Gateway
- Port 5001: Users Service
- Port 5002: Recipes Service

The development servers were stopped before repeating
the repository-wide regression suite.

Final verification command:

    python -m pytest -v -x --tb=short

Final results:

- 124 tests collected.
- 124 tests passed.
- Zero failures.
- Zero errors.
- One existing urllib3/LibreSSL compatibility warning.
- Total execution time: 72.99 seconds.
- Regression pass rate: 100%.

All 35 microservices integration tests and all 89
application tests passed.

No application code changes were required to resolve
the integration-test setup errors.

The new nutrition comparison endpoint was verified
through manual HTTP and resilience experiments.

Implementation commit: 7598c65

### Challenge Completion

All challenge requirements have been satisfied:

- Sequential baseline implementation and measurement.
- Concurrent asynchronous implementation.
- 65.91% average latency reduction.
- Approximately 2.93x performance speedup.
- Independent two-second request timeouts.
- Graceful connection-error and timeout fallbacks.
- Preservation of successful partial results.
- Explicit execution-model justification.
- Existing endpoint verification.
- Complete repository regression verification.
- Implementation committed and pushed to GitHub.

Challenge status: COMPLETE.
