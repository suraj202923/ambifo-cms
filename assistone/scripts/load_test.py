import argparse
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.security.service_auth import sign_service_jwt  # noqa: E402


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    fraction = rank - low
    return ordered[low] + (ordered[high] - ordered[low]) * fraction


def summarize(results: list[tuple[int, float, str]]) -> dict:
    latencies = [item[1] for item in results]
    errors = [item for item in results if item[0] >= 400]
    return {
        "requests": len(results),
        "errors": len(errors),
        "error_rate": round(len(errors) / len(results), 4) if results else 0.0,
        "p50_ms": round(percentile(latencies, 50) * 1000, 2),
        "p95_ms": round(percentile(latencies, 95) * 1000, 2),
        "p99_ms": round(percentile(latencies, 99) * 1000, 2),
        "mean_ms": round(statistics.mean(latencies) * 1000, 2) if latencies else 0.0,
        "status_codes": {str(code): sum(1 for item in results if item[0] == code) for code in sorted({item[0] for item in results})},
    }


def signed_headers(signing_key: str, crm_user_id: int, email: str, is_admin: bool) -> dict[str, str]:
    token = sign_service_jwt(
        {"crm_user_id": crm_user_id, "email": email, "is_admin": is_admin, "assignee_customer_ids": []},
        signing_key,
    )
    return {"Authorization": f"Bearer {token}"}


def run_one(url: str, headers: dict[str, str], timeout: float) -> tuple[int, float, str]:
    request = urllib.request.Request(url, headers=headers, method="GET")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
            return response.status, time.perf_counter() - started, ""
    except urllib.error.HTTPError as exc:
        exc.read()
        return exc.code, time.perf_counter() - started, f"HTTP {exc.code}"
    except Exception as exc:
        return 0, time.perf_counter() - started, str(exc)


def run_load(url: str, requests: int, concurrency: int, headers: dict[str, str], timeout: float) -> dict:
    if requests < 1 or concurrency < 1:
        raise ValueError("requests and concurrency must be >= 1")
    results: list[tuple[int, float, str]] = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(run_one, url, headers, timeout) for _ in range(requests)]
        for future in as_completed(futures):
            results.append(future.result())
    return summarize(results)


def main() -> int:
    parser = argparse.ArgumentParser(description="AssistOne lightweight HTTP load test")
    parser.add_argument("--url", default="http://localhost:8000/health")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--max-error-rate", type=float, default=0.01)
    parser.add_argument("--admin", action="store_true")
    parser.add_argument("--signing-key", default=os.environ.get("ASSISTONE_SERVICE_SIGNING_KEY", ""))
    parser.add_argument("--crm-user-id", type=int, default=1)
    parser.add_argument("--email", default="loadtest@ambifo.com")
    args = parser.parse_args()

    headers: dict[str, str] = {}
    if args.admin:
        if not args.signing_key:
            parser.error("--admin requires --signing-key or ASSISTONE_SERVICE_SIGNING_KEY")
        headers = signed_headers(args.signing_key, args.crm_user_id, args.email, True)

    report = run_load(args.url, args.requests, args.concurrency, headers, args.timeout)
    print(json.dumps(report, indent=2))
    return 1 if report["error_rate"] > args.max_error_rate else 0


if __name__ == "__main__":
    raise SystemExit(main())
