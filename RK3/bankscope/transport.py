from dataclasses import dataclass
from time import perf_counter
from threading import BoundedSemaphore

import httpx

from bankscope.config import Config


@dataclass
class HttpResult:
    status_code: int | None
    data: object
    duration_ms: float
    error: str | None = None


class HttpTransport:
    def __init__(self, config: Config, transport=None):
        self.config = config

        self._semaphore = BoundedSemaphore(
            config.parallelism
        )

        self._client = httpx.Client(
            timeout=config.timeout,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        )

    def request(
        self,
        service,
        method,
        path,
        token=None,
        json=None,
        params=None,
        headers=None,
        content=None,
    ):
        method = method.upper()

        if method not in ("GET", "HEAD", "OPTIONS"):
            if not self.config.mutations_allowed:
                if not (
                    service == "task"
                    and method == "POST"
                    and path == "/auth/login"
                ):
                    return HttpResult(
                        None, None, 0.0,
                        "Изменение данных не разрешено"
                    )

        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("Некорректный путь запроса")

        url = self.config.services[service].rstrip("/") + path

        request_headers = dict(headers or {})

        if token:
            request_headers["Authorization"] = f"Bearer {token}"

        with self._semaphore:
            started = perf_counter()

            try:
                response = self._client.request(
                    method=method,
                    url=url,
                    json=json,
                    params=params,
                    headers=request_headers,
                    content=content,
                )

                elapsed = (perf_counter() - started) * 1000

                try:
                    data = response.json()
                except ValueError:
                    data = None

                return HttpResult(
                    status_code=response.status_code,
                    data=data,
                    duration_ms=elapsed,
                )

            except httpx.TimeoutException:
                return HttpResult(
                    None,
                    None,
                    (perf_counter() - started) * 1000,
                    "Превышено время ожидания",
                )

            except httpx.RequestError:
                return HttpResult(
                    None,
                    None,
                    (perf_counter() - started) * 1000,
                    "Сетевая ошибка",
                )

    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()