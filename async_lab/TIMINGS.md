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

## Summary Comparison

| Execution Method | Requests | Elapsed Time | Speedup |
|------------------|----------|--------------|---------|
| Synchronous sequential | 3 | 3.083 seconds | 1.00x |
| Threaded concurrent (average) | 3 | 1.014065889 seconds | 3.04x |
| Asyncio concurrent | 3 | Pending | Pending |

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


## Experiment 4: Asyncio Concurrent I/O Requests

Pending implementation and measurement.
