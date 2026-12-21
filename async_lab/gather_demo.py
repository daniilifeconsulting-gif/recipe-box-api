"""
Asyncio Tasks and Gather Experiment
Date: December 21, 2026

Purpose:
Demonstrate concurrent task scheduling, overlapping non-blocking
waits, elapsed-time measurement, and the difference between
completion order and result order.

Experiment 1: Concurrent tasks
    A = 1 second
    B = 2 seconds
    C = 3 seconds

Observed results:
    ['A done after 1s', 'B done after 2s', 'C done after 3s']

Measured elapsed time: 3.001441083 seconds.

Experiment 2: Completion logging
Added FINISHED messages to the worker coroutine.

Observed output:
    FINISHED: A done after 1s
    FINISHED: B done after 2s
    FINISHED: C done after 3s
    Results: ['A done after 1s', 'B done after 2s', 'C done after 3s']

Measured elapsed time: 3.0015024589999997 seconds.

Experiment 3: Rearranged delays
    A = 3 seconds
    B = 1 second
    C = 2 seconds

The input order to asyncio.gather remained A, B, C.

Observed output:
    FINISHED: B done after 1s
    FINISHED: C done after 2s
    FINISHED: A done after 3s
    Results: ['A done after 3s', 'B done after 1s', 'C done after 2s']

Measured elapsed time: 3.001502833 seconds.

Performance comparison:
    Theoretical sequential duration: 6 seconds
    Concurrent run 1: 3.001441083 seconds
    Concurrent run 2: 3.0015024589999997 seconds
    Concurrent run 3: 3.001502833 seconds

All three concurrent runs completed in approximately 3 seconds.
The independent non-blocking waits overlapped rather than
accumulating sequentially.

The sequential duration is theoretical, not a measured benchmark.

Key concepts:

1. Coroutine objects:
   Calling a Python async function creates a coroutine object
   without immediately executing its body.

2. Task scheduling:
   asyncio.create_task() schedules a coroutine on the running
   event loop, allowing it to execute concurrently with other tasks.

3. Cooperative scheduling:
   await asyncio.sleep() suspends the current coroutine without
   blocking the event loop thread.

4. Gathering results:
   asyncio.gather() waits for all supplied awaitables to complete
   successfully and returns their results in input order,
   regardless of completion order.

5. Concurrent timing rule:
   For independent non-blocking waits started together,
   total elapsed time approximates the longest individual wait
   rather than the sum of all waits.

Python versus JavaScript:

JavaScript's Promise.all() and Python's asyncio.gather() both
collect concurrent results in input order.

Calling a JavaScript async function begins executing its body
and returns a Promise. Calling a Python async function only
creates a coroutine object.

Python coroutines must be awaited or scheduled for execution.
asyncio.create_task() explicitly schedules coroutines, while
asyncio.gather() can also schedule coroutine objects directly.

Final takeaway:
Completion order depends on when each task finishes.
Result order depends on the order of arguments passed to gather.
Concurrency improves efficiency by overlapping independent
non-blocking waits while maintaining event loop responsiveness.
"""

import asyncio
import time


async def worker(name, delay):
    await asyncio.sleep(delay)
    msg = f"{name} done after {delay}s"
    print("FINISHED:", msg)
    return msg


async def main():
    start = time.perf_counter()

    task1 = asyncio.create_task(worker("A", 3))
    task2 = asyncio.create_task(worker("B", 1))
    task3 = asyncio.create_task(worker("C", 2))

    results = await asyncio.gather(task1, task2, task3)

    end = time.perf_counter()
    elapsed = end - start

    print("Results:", results)
    print("Elapsed:", elapsed, "seconds")


if __name__ == "__main__":
    asyncio.run(main())
