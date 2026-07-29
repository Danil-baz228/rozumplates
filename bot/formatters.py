from __future__ import annotations

import html

from bot.hsc_client import SearchResult
from bot.hsc_data import region_name, tsc_title, vehicle_title


def filter_line(region_id: str, tsc_code: str, vehicle_type: str) -> str:
    return (
        f"📍 {html.escape(region_name(region_id))} / "
        f"🏢 {html.escape(tsc_title(tsc_code))} / "
        f"🚘 {html.escape(vehicle_title(vehicle_type))}"
    )


def format_search_result(result: SearchResult) -> str:
    title = f"🔢 Комбінація <b>{html.escape(result.number)}</b>"
    meta = f"⚙️ Фільтр: {filter_line(result.region_id, result.tsc_code, result.vehicle_type)}"
    stamp = f"🕒 Станом на: {html.escape(result.stamp)}" if result.stamp else "🕒 Станом на: невідомо"

    if not result.records:
        return f"{title}\n{meta}\n{stamp}\n\n😔 Нічого не знайдено."

    lines = [title, meta, stamp, "", "✅ Знайдено:"]
    for item in result.records:
        lines.append(
            f"🚗 <b>{html.escape(item.plate)}</b> — {html.escape(item.price)} грн — {html.escape(item.location)}"
        )
    return "\n".join(lines)


def format_pack_results(results: list[SearchResult]) -> str:
    found = [result for result in results if result.records]
    if not found:
        checked = ", ".join(result.number for result in results)
        return f"😔 По цих комбінаціях нічого не знайдено:\n{html.escape(checked)}"

    lines = ["✅ Знайдені номери:"]
    for result in found:
        lines.append("")
        lines.append(f"🔢 <b>{html.escape(result.number)}</b>")
        for item in result.records:
            lines.append(
                f"🚗 {html.escape(item.plate)} — {html.escape(item.price)} грн — {html.escape(item.location)}"
            )

    absent = [result.number for result in results if not result.records]
    if absent:
        lines.append("")
        lines.append("😔 Без результатів:")
        lines.append(html.escape(", ".join(absent)))
    return "\n".join(lines)


def split_message(text: str, limit: int = 3900) -> list[str]:
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in text.splitlines():
        line_len = len(line) + 1
        if current and current_len + line_len > limit:
            chunks.append("\n".join(current))
            current = []
            current_len = 0
        current.append(line)
        current_len += line_len
    if current:
        chunks.append("\n".join(current))
    return chunks
