"""
Event Loop Stall Experiment
Date: December 21, 2026

Experiment 1: Two non-blocking coroutines
Both coroutines used await asyncio.sleep(1).

Observed output:
    coroutine_one: start
    coroutine_two: start
    coroutine_one: end
    coroutine_two: end

Both coroutines started before either completed,
demonstrating cooperative scheduling.

Experiment 2: Blocking version
coroutine_blocking used time.sleep(1).

Observed output:
    coroutine_one: start
    coroutine_two: start
    coroutine_blocking: start
    coroutine_blocking: end
    coroutine_one: end
    coroutine_two: end

Measured elapsed time: 1.006 seconds.

The blocking call prevented the event loop from
resuming the other coroutines until it finished.

Experiment 3: Non-blocking version
coroutine_blocking used await asyncio.sleep(1).

Observed output:
    coroutine_one: start
    coroutine_two: start
    coroutine_blocking: start
    coroutine_one: end
    coroutine_two: end
    coroutine_blocking: end

Measured elapsed time: 1.002 seconds.

All three coroutines cooperatively suspended execution,
allowing the event loop to remain available.

Performance comparison:
    Blocking:     1.006 seconds
    Non-blocking: 1.002 seconds
    Difference:   0.004 seconds (approximately 0.4%)

The small timing difference does not establish a meaningful
speed improvement because only one timed run of each
version was recorded.

The primary improvement is event loop responsiveness,
rather than total execution time.

Stall rule:
Because coroutines share the same event loop thread,
a blocking call like time.sleep(1) prevents control
from returning to the event loop, so other coroutines
cannot make progress until the blocking operation finishes.
"""

import asyncio
import time


async def main():

    async def coroutine_one():
        print("coroutine_one: start")
        await asyncio.sleep(1)
        print("coroutine_one: end")

    async def coroutine_two():
        print("coroutine_two: start")
        await asyncio.sleep(1)
        print("coroutine_two: end")

    async def coroutine_blocking():
        print("coroutine_blocking: start")
        await asyncio.sleep(1)
        print("coroutine_blocking: end")

    await asyncio.gather(
        coroutine_one(),
        coroutine_two(),
        coroutine_blocking()
    )


if __name__ == "__main__":
    start = time.perf_counter()
    asyncio.run(main())
    end = time.perf_counter()
    print(f"elapsed: {end - start:.3f} seconds")
