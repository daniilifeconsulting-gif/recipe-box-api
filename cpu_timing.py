import time
import threading


def count_up_to(n):
    x = 0
    while x < n:
        x += 1
    return x


def count_in_thread(n, results):
    results.append(count_up_to(n))


def main():
    n = 20_000_000

    # Experiment 1: Sequential CPU execution
    start = time.perf_counter()

    r1 = count_up_to(n)
    r2 = count_up_to(n)
    r3 = count_up_to(n)

    end = time.perf_counter()

    sequential_elapsed = end - start

    assert r1 == n, "First count is incorrect"
    assert r2 == n, "Second count is incorrect"
    assert r3 == n, "Third count is incorrect"

    print("=== SEQUENTIAL CPU EXPERIMENT ===")
    print("Iterations per call:", n)
    print("Total iterations:", n * 3)
    print("Sequential results:", r1, r2, r3)
    print("Validation: All three results passed")
    print(f"Sequential elapsed: {sequential_elapsed:.9f} seconds")

    # Experiment 2: Threaded CPU execution
    results = []

    t1 = threading.Thread(target=count_in_thread, args=(n, results))
    t2 = threading.Thread(target=count_in_thread, args=(n, results))
    t3 = threading.Thread(target=count_in_thread, args=(n, results))

    start = time.perf_counter()

    t1.start()
    t2.start()
    t3.start()

    t1.join()
    t2.join()
    t3.join()

    end = time.perf_counter()

    threaded_elapsed = end - start

    assert len(results) == 3, "Expected three results"
    assert results == [n, n, n], "Threaded results are incorrect"

    print()
    print("=== THREADED CPU EXPERIMENT ===")
    print("Iterations per thread:", n)
    print("Total iterations:", n * 3)
    print("Threaded results:", results)
    print("Validation: All three results passed")
    print(f"Threaded elapsed: {threaded_elapsed:.9f} seconds")

    # Performance comparison
    speedup = sequential_elapsed / threaded_elapsed
    percent_change = (
        (threaded_elapsed - sequential_elapsed)
        / sequential_elapsed
    ) * 100

    print()
    print("=== PERFORMANCE COMPARISON ===")
    print(f"Sequential: {sequential_elapsed:.9f} seconds")
    print(f"Threaded: {threaded_elapsed:.9f} seconds")
    print(f"Threaded speedup: {speedup:.4f}x")
    print(f"Elapsed time change: {percent_change:+.2f}%")


if __name__ == "__main__":
    main()
