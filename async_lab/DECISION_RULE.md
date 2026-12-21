# DRAFT — Execution Model Decision Rule

## 1. Synchronous Execution

When I/O is infrequent, the workload is small, or latency is
not a major concern, I would prefer synchronous code because
it is simpler to write, debug, test, and maintain.

I would avoid threads or asynchronous execution in this
situation because the additional complexity may outweigh
the performance benefits.

## 2. Threaded Execution

When a workload is I/O-bound and involves significant waiting,
I would prefer threads because they allow independent
operations to overlap their waiting periods.

My HTTP experiment demonstrated this by reducing execution
time from 3.083 seconds to approximately 1.014 seconds,
achieving a 3.04x speedup.

I would avoid sequential execution in this situation because
unnecessary blocking increases total execution time.

I would also avoid processes here because the work is mostly
waiting on I/O, not heavy CPU processing, so extra processes
would add overhead without a clear benefit.

## 3. Multiprocessing

When a workload is CPU-bound and consists of pure Python
calculations, I would prefer multiprocessing in theory because
separate processes can utilize multiple CPU cores without
sharing the same GIL.

I would not choose threads for CPU parallelism because my
counting experiment demonstrated only a small performance
improvement compared with the substantial improvement
observed in my I/O-bound experiment.

My original sequential CPU baseline was approximately
1.133 seconds, compared with approximately 1.110 seconds
for threaded execution, representing only a 1.02x speedup.

Multiprocessing has not yet been benchmarked.

## 4. Asynchronous Execution

I would consider asynchronous execution for workloads
involving many concurrent I/O operations because it can
overlap waiting without requiring a separate thread for
every operation.

However, I would not yet recommend asyncio over threading
based on performance because I have not measured its
execution time or evaluated its implementation complexity.

## Decision Rule Status

Status: DRAFT

This decision rule remains a DRAFT until I complete the
asyncio experiment and compare its results with my
synchronous and threaded measurements.
