import asyncio
import time

import httpx


BASE_URL = "http://127.0.0.1:5001"

URLS = [
    f"{BASE_URL}/nutrition/eggs",
    f"{BASE_URL}/nutrition/eggs",
    f"{BASE_URL}/nutrition/eggs",
]


async def main():
    async with httpx.AsyncClient() as client:
        start = time.perf_counter()

        # Create all three coroutine objects.
        coros = [client.get(url) for url in URLS]

        # Schedule concurrent requests and collect responses.
        responses = await asyncio.gather(*coros)

        # Process responses in their original input order.
        for i, response in enumerate(responses, start=1):
            print(f"Request {i}:")
            print("Status code:", response.status_code)
            print("Response data:", response.json())

        end = time.perf_counter()

    elapsed = end - start
    print(f"Total elapsed: {elapsed:.9f} seconds")


if __name__ == "__main__":
    asyncio.run(main())
