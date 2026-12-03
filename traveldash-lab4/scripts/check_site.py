"""Check a deployed TravelDash demo; use --load only on your own test deployment."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
from statistics import mean
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(base, path):
    try:
        result = build_opener(NoRedirect()).open(
            Request(base + path, headers={"User-Agent": "TravelDash-Lab4/1.0"}),
            timeout=10,
        )
    except HTTPError as error:
        result = error
    except (URLError, OSError):
        return 0, {}, b""
    with result:
        try:
            return result.code, result.headers, result.read(1_048_576)
        except OSError:
            return 0, {}, b""


def smoke(base):
    okay = True

    def show(description, success, code):
        nonlocal okay
        okay &= success
        print(f"{'OK' if success else 'FAIL':4} {description}: HTTP {code or 'нет ответа'}")

    for path in (
        "/", "/tours/", "/cart/", "/login/", "/register/", "/privacy/", "/consent/",
        "/tours/santorini/", "/tours/bali/", "/tours/cappadocia/", "/tours/istanbul/",
        "/static/agency/styles.css", "/static/agency/app.js", "/media/demo/santorini.jpg",
    ):
        code, headers, _ = request(base, path)
        show(path, code == 200, code)
        if path == "/":
            for name in ("Strict-Transport-Security", "Content-Security-Policy",
                         "X-Content-Type-Options", "X-Frame-Options"):
                print(f"     {name}: {headers.get(name, 'нет')}")

    code, headers, _ = request(base, "/account/")
    redirect_path = urlsplit(headers.get("Location", "")).path
    show("кабинет без входа перенаправляет на /login/", code == 302 and redirect_path == "/login/", code)
    code, _, _ = request(base, "/api/profile")
    show("профиль без сессии защищён", code == 401, code)
    code, headers, _ = request(base, "/privacy/download/")
    show("политика скачивается", code == 200 and headers.get("Content-Disposition", "").startswith("attachment"), code)

    for path, check in (
        ("/api/health", lambda data: data.get("status") == "ok" and data.get("database") == "PostgreSQL"),
        ("/api/search?" + urlencode({"q": "Босфор"}), lambda data: bool(data["items"])),
    ):
        code, _, body = request(base, path)
        try:
            success = code == 200 and bool(check(json.loads(body)))
        except (ValueError, KeyError, TypeError, AttributeError):
            success = False
        show(path, success, code)
    return okay


def benchmark(base):
    def sample(_):
        start = perf_counter()
        code, _, _ = request(base, "/")
        return code, (perf_counter() - start) * 1000

    print("\nЗапросов | Потоков | RPS | Среднее, мс | p95, мс | Успешно | Ошибок")
    for workers in (10, 50):
        start = perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            runs = list(pool.map(sample, range(100)))
        elapsed = perf_counter() - start
        times = sorted(time for _, time in runs)
        statuses = Counter(code for code, _ in runs)
        passed = statuses.pop(200, 0)
        print(f"100 | {workers} | {100 / elapsed:.1f} | {mean(times):.1f} | "
              f"{times[ceil(.95 * len(times)) - 1]:.1f} | {passed} | {100 - passed}")
        if statuses:
            print("Коды ошибок (0 — нет ответа):", dict(sorted(statuses.items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Корневой адрес своего TravelDash, например https://example.com")
    parser.add_argument("--load", action="store_true",
                        help="после проверок выполнить две серии по 100 GET для своего стенда")
    args = parser.parse_args()
    url = urlsplit(args.url)
    if (
        url.scheme not in ("http", "https") or not url.hostname or url.path not in ("", "/")
        or url.username is not None or url.query or url.fragment
    ):
        parser.error("нужен HTTP(S)-адрес без учётных данных, пути, параметров и фрагмента")
    base = f"{url.scheme}://{url.netloc}"
    if url.scheme == "http":
        print("HTTP: это локальная проверка, сертификат HTTPS не проверяется.")
    if not smoke(base):
        return 1
    if args.load:
        benchmark(base)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
