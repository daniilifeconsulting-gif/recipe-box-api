# Execution Model Decision Rule

We choose the execution model based on the workload and measured
performance, not assumptions.

## Execution Models

### Synchronous (Single-Threaded)

Use when logic is simple, calls are few or dependent, and current
performance is acceptable. Synchronous execution is generally
easier to read, maintain, and debug.

### Threads

Use threading for independent I/O-bound workloads when libraries
provide blocking interfaces, such as `requests` or `httpx.Client`.

Tools such as ThreadPoolExecutor allow multiple blocking HTTP or
database operations to overlap, provided shared resources are
managed safely.

### Asyncio

Use asyncio for I/O-bound workloads with async-compatible libraries
and independent operations that can safely overlap.

This approach is particularly useful when reducing total wall-clock
latency is important.

Recommended pattern:

```python
async with httpx.AsyncClient() as client:
    # Create coroutines first; gather lets their I/O overlap.
    coros = [client.get(url) for url in URLS]
    responses = await asyncio.gather(*coros)
```

#### Benchmark Evidence

Both experiments used the same machine, endpoint, HTTP client,
and three identical requests to the local slow HTTP service.

| Execution model | Requests | Elapsed time |
|---|---:|---:|
| Sequential async | 3 | 3.045110166 s |
| Concurrent async | 3 | 1.020152584 s |

- Speedup: approximately 2.98x
- Elapsed time reduction: approximately 66.50%
- Successful responses: 3 of 3 in each experiment

Concurrent execution was roughly three times faster because
independent network waiting periods overlapped instead of stacking.

See [TIMINGS.md](TIMINGS.md) for detailed measurements, methodology,
and benchmark limitations.

### Multiprocessing

Consider multiprocessing for CPU-bound workloads that benefit from
using multiple CPU cores, such as heavy computation or data processing.

Account for process creation, communication, and serialization overhead.

## Important Constraints

- Async does not inherently make a single HTTP call faster.
- Async and threading do not inherently solve pure Python CPU-bound
  performance problems in standard GIL-enabled CPython.
- Dependent requests may still require sequential execution.
- Concurrency must respect API rate limits and server capacity.
- Consider connection limits, timeouts, error handling, and shared
  resource safety.
- Additional complexity must be justified by measurable benefits.

## Rule of Thumb

- **Sync** for simple or dependent workflows.
- **Threads** for blocking I/O libraries.
- **Asyncio** for independent asynchronous I/O.
- **Multiprocessing** for substantial CPU-heavy workloads.
- Always validate execution model decisions with real measurements.

---

## Async Flask Views: Team Engineering Rules

### 1. Use Async for Independent I/O

Use async Flask views when a single incoming request needs
multiple independent asynchronous I/O operations.

Use asyncio.gather() when the operations can overlap and
their results are required before returning a response.

### 2. Blocking Operations Remain Blocking

Declaring a function with async def does not automatically
make synchronous database queries or other blocking
operations asynchronous.

Any blocking operation executed on the event loop thread
pauses other overlapping work on that loop until it finishes.

### 3. Placement Matters

Blocking operations before or after the concurrent async
section add serialized latency without interrupting that
section's overlap.

Blocking operations executed while other async tasks are
active can stall those tasks.

Slow or unpredictable synchronous operations should be
isolated appropriately or replaced with async-compatible
alternatives.

### 4. Respect Server Capacity Limits

Async improves individual request latency by overlapping
independent I/O.

Under Flask's traditional WSGI model, each incoming request
still occupies a worker until completion.

Async does not automatically increase worker counts,
eliminate resource limits, or provide CPU parallelism.

Shorter request durations may improve throughput by freeing
workers sooner, but server-wide capacity must be measured
independently.

### 5. Measure Before Making Performance Claims

Recipe Box API measurements:

- Original async view: 1.090756 seconds.
- With synchronous ORM query: 1.103542 seconds.
- After removing ORM query: 1.091652 seconds.

All three conditions returned HTTP 200 and all three
nutrition responses.

These results support request-local concurrency but do not
establish the exact cost of the database query or production
server throughput.

### 6. Preserve Reliability

Async endpoints must still consider:

- Request and upstream timeouts.
- Error handling and graceful partial results.
- Connection and concurrency limits.
- Database session safety.
- Authentication and authorization.
- Data consistency.
- Resource consumption.

Performance improvements must not compromise security,
correctness, or reliability.
