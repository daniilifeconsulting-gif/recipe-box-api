import asyncio

import httpx
from config import DevelopmentConfig


TIMEOUT_SECONDS = 0.5


async def fetch_with_timeout(client, url):
    try:
        response = await asyncio.wait_for(
            client.get(url),
            timeout=TIMEOUT_SECONDS,
        )

        response.raise_for_status()

        return {
            "status": "success",
            "url": url,
            "data": response.json(),
        }

    except asyncio.TimeoutError:
        return {
            "status": "timeout",
            "url": url,
            "data": None,
        }


async def fetch_many_with_timeouts(client, urls) -> list[dict]:
    coros = [
        fetch_with_timeout(client, url)
        for url in urls
    ]

    results = await asyncio.gather(*coros)

    return results

async def main():
    config = DevelopmentConfig()
    base_url = config.SLOW_SERVICE_BASE_URL.rstrip("/")

    urls = [
        f"{base_url}/nutrition/eggs",
        f"{base_url}/health",
        f"{base_url}/nutrition/tomatoes",
    ]

    async with httpx.AsyncClient() as client:
        results = await fetch_many_with_timeouts(
            client,
            urls,
        )

    for index, result in enumerate(results, start=1):
        print(
            f"Request {index}: "
            f"status={result['status']} | "
            f"url={result['url']}"
        )

    successful = sum(
        result["status"] == "success"
        for result in results
    )

    timed_out = sum(
        result["status"] == "timeout"
        for result in results
    )

    print(f"Total requests: {len(results)}")
    print(f"Successful: {successful}")
    print(f"Timed out: {timed_out}")


if __name__ == "__main__":
    asyncio.run(main())