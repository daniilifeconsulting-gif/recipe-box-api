# Python Async/Await — Coroutine Fundamentals

## JavaScript vs. Python

In JavaScript, calling an async function immediately begins
executing its body and returns a Promise representing its
eventual result, whereas calling an async function in Python
only creates a coroutine object without starting its execution.

In Python, the coroutine must be awaited or scheduled for
execution, and asyncio.run() provides an explicit entry point
for running asynchronous code from a synchronous script.

JavaScript does not require an equivalent explicit event loop
entry point because its runtime already manages asynchronous
execution.

## Core Concepts

- `async def`: Defines a coroutine function.
- `fetch_data`: References the coroutine function.
- `fetch_data()`: Creates a coroutine object.
- `await fetch_data()`: Executes the coroutine in this example
  and retrieves its return value.
- `asyncio.run()`: Creates and manages an event loop, runs the
  coroutine to completion, and closes the event loop.
- `asyncio.sleep()`: Suspends the current coroutine without
  blocking the event loop.

## Experiment 1: Unawaited Coroutine

Observed output:

    after call
    result is: <coroutine object fetch_data at ...>
    RuntimeWarning: coroutine 'fetch_data' was never awaited

Conclusion: Calling a coroutine function does not immediately
execute its body.

## Experiment 2: Awaiting a Coroutine

Observed output:

    inside
    got: 42
    after asyncio.run

Conclusion: Awaiting the coroutine executes its body and
retrieves its return value. The previous warning disappeared.

## Experiment 3: Nested Awaits

Execution chain:

    main -> outer -> inner -> asyncio.sleep(1)

Predicted and verified output:

    main: before await outer
    outer: before await inner
    inner: start
    inner: end
    outer: after await inner, got: inner result
    main: after await outer, got: outer result
    after asyncio.run

The actual output matched the predicted order exactly.

No warnings or errors occurred.

## Key Takeaway

Asynchronous syntax does not automatically create concurrency.

Nested awaits execute sequentially when each coroutine depends
on another coroutine's result.

When a coroutine suspends, the event loop can execute other
scheduled tasks if any are available.

Independent concurrent tasks will be explored in the next
asyncio experiments.
