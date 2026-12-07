#!/usr/bin/env python3
"""Fire a burst of requests to show usage-plan throttling (HTTP 429 once the burst limit is exceeded).

Usage: python scripts/throttle_demo.py --url https://<id>.execute-api.<region>.amazonaws.com/prod --key <api-key> [-n 100]
"""
import argparse
import collections
import concurrent.futures
import urllib.error
import urllib.request


def hit(url: str, key: str) -> int:
    request = urllib.request.Request(f"{url}/resume/personal", headers={"x-api-key": key})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("-n", type=int, default=100, help="number of requests")
    args = parser.parse_args()

    with concurrent.futures.ThreadPoolExecutor(max_workers=25) as pool:
        counts = collections.Counter(pool.map(lambda _: hit(args.url, args.key), range(args.n)))
    for status, count in sorted(counts.items()):
        print(f"HTTP {status}: {count}")
    print("429 responses prove the usage-plan rate/burst limit is enforced." if 429 in counts
          else "No 429s: raise -n or lower ThrottleRate/ThrottleBurst and redeploy.")


if __name__ == "__main__":
    main()
