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
