from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from bs4 import BeautifulSoup
from curl_cffi.requests import AsyncSession, RequestsError

from bot.hsc_data import tsc_value_for_hsc


HSC_URL = "https://opendata.hsc.gov.ua/check-leisure-license-plates/"
PLATE_RE = re.compile(r"^[A-ZА-ЯІЇЄ]{1,4}\d{4}[A-ZА-ЯІЇЄ]{0,4}$")


@dataclass(frozen=True)
class PlateRecord:
    plate: str
    price: str
    location: str


@dataclass(frozen=True)
class SearchResult:
    number: str
    region_id: str
    tsc_code: str
    vehicle_type: str
    stamp: str
    records: list[PlateRecord]

    @property
    def found(self) -> bool:
        return bool(self.records)


class HscClientError(RuntimeError):
    pass


class HscClient:
    def __init__(self, timeout_seconds: int = 35, proxy_url: str | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self.proxy_url = proxy_url

    async def search(self, *, region_id: str, tsc_code: str, vehicle_type: str, number: str) -> SearchResult:
        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "uk-UA,uk;q=0.9,ru;q=0.8,en;q=0.7",
            "Cache-Control": "no-cache",
            "Referer": HSC_URL,
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0.0.0 Safari/537.36"
            ),
        }

        try:
            async with AsyncSession(impersonate="chrome120", timeout=self.timeout_seconds, proxy=self.proxy_url) as session:
                page = await session.get(HSC_URL, headers=headers)
                self._raise_for_bad_response(page.status_code, page.text)
                csrf = self._extract_csrf(page.text)

                payload = {
                    "region": region_id,
                    "tsc": tsc_value_for_hsc(tsc_code),
                    "type_venichle": vehicle_type,
                    "number": number,
                    "csrfmiddlewaretoken": csrf,
                }
                post_headers = {**headers, "Origin": "https://opendata.hsc.gov.ua"}
                response = await session.post(HSC_URL, data=payload, headers=post_headers)
                self._raise_for_bad_response(response.status_code, response.text)
        except RequestsError as exc:
            if self.proxy_url:
                raise HscClientError(
                    "Не вдалося підключитися до HSC через HSC_PROXY_URL. Перевір адресу проксі або прибери HSC_PROXY_URL у Render Environment."
                ) from exc
            raise HscClientError("Не вдалося підключитися до HSC. Сервер або мережа тимчасово недоступні.") from exc

        stamp, records = self._parse_result(response.text)
        return SearchResult(
            number=number,
            region_id=region_id,
            tsc_code=tsc_code,
            vehicle_type=vehicle_type,
            stamp=stamp,
            records=records,
        )

    @staticmethod
    def _extract_csrf(html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        token_input = soup.find("input", attrs={"name": "csrfmiddlewaretoken"})
        token = token_input.get("value") if token_input else None
        if not token:
            raise HscClientError("Не вдалося отримати токен форми HSC. Сайт міг тимчасово змінити сторінку.")
        return token

    @staticmethod
    def _parse_result(html: str) -> tuple[str, list[PlateRecord]]:
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text("\n", strip=True)
        stamp_match = re.search(r"станом на:\s*([0-9/,: ]+)", text)
        stamp = stamp_match.group(1).strip() if stamp_match else ""

        records: list[PlateRecord] = []
        for row in soup.select("table tr"):
            cells = [cell.get_text(" ", strip=True) for cell in row.select("td")]
            if len(cells) != 3 or not PLATE_RE.fullmatch(cells[0]):
                continue
            records.append(PlateRecord(plate=cells[0], price=cells[1], location=cells[2]))
        return stamp, records

    @staticmethod
    def _raise_for_bad_response(status_code: int, text: Optional[str]) -> None:
        body = text or ""
        if status_code >= 400:
            raise HscClientError(f"HSC повернув помилку HTTP {status_code}.")
        if "Access Denied" in body or "errors.edgesuite.net" in body:
            raise HscClientError(
                "HSC заблокував автоматичний запит. Спробуй інший сервер/IP або запусти бота там, де сайт відкривається."
            )

