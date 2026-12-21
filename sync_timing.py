import time
import httpx

BASE_URL = "http://127.0.0.1:5001"

start = time.perf_counter()

for i in range(5):
    response = httpx.get(f"{BASE_URL}/nutrition/eggs")
    print(f"Request {i + 1}: Status code {response.status_code}")

end = time.perf_counter()

elapsed = end - start

print(f"Total elapsed time: {elapsed:.3f} seconds")