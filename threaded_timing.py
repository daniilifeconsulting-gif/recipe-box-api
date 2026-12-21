import time
import httpx
import threading


def fetch_one(client, url, results):
    response = client.get(url)
    results.append(response.status_code)


def main():
    client = httpx.Client(base_url="http://127.0.0.1:5001")
    results = []
    url = "/nutrition/eggs"

    t1 = threading.Thread(target=fetch_one, args=(client, url, results))
    t2 = threading.Thread(target=fetch_one, args=(client, url, results))
    t3 = threading.Thread(target=fetch_one, args=(client, url, results))

    start = time.perf_counter()

    t1.start()
    t2.start()
    t3.start()

    t1.join()
    t2.join()
    t3.join()

    end = time.perf_counter()

    print("Results:", results)
    print("Elapsed:", end - start, "seconds")

    client.close()


if __name__ == "__main__":
    main()
