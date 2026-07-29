from __future__ import annotations

import asyncio
import html
import logging

from aiogram import Bot

from bot.formatters import format_search_result
from bot.hsc_client import HscClient, HscClientError
from bot.storage import Storage


logger = logging.getLogger(__name__)


async def hunt_loop(
    *,
    bot: Bot,
    storage: Storage,
    hsc_client: HscClient,
    interval_seconds: int,
) -> None:
    await asyncio.sleep(5)
    while True:
        try:
            await check_active_hunts(bot=bot, storage=storage, hsc_client=hsc_client)
        except Exception:
            logger.exception("Unexpected hunt loop error")
        await asyncio.sleep(interval_seconds)


async def check_active_hunts(*, bot: Bot, storage: Storage, hsc_client: HscClient) -> None:
    hunts = await storage.list_active_hunts()
    for hunt in hunts:
        try:
            result = await hsc_client.search(
                region_id=hunt.region_id,
                tsc_code=hunt.tsc_code,
                vehicle_type=hunt.vehicle_type,
                number=hunt.number,
            )
        except HscClientError as exc:
            await storage.mark_checked(hunt.id, error=str(exc))
            logger.warning("HSC check failed for hunt %s: %s", hunt.id, exc)
            continue

        await storage.mark_checked(hunt.id)
        if not result.records:
            continue

        await storage.deactivate_hunt(hunt.id)
        await bot.send_message(
            hunt.chat_id,
            "Номер з'явився. Заявку вимкнено.\n\n" + format_search_result(result),
        )

