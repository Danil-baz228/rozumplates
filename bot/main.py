from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import load_config
from bot.handlers import router
from bot.hsc_client import HscClient
from bot.hunt_worker import hunt_loop
from bot.storage import Storage


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config = load_config()
    storage = Storage(config.database_path)
    await storage.init()

    hsc_client = HscClient(timeout_seconds=config.hsc_timeout_seconds, proxy_url=config.hsc_proxy_url)
    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(router)

    asyncio.create_task(
        hunt_loop(
            bot=bot,
            storage=storage,
            hsc_client=hsc_client,
            interval_seconds=config.hunt_interval_seconds,
        )
    )

    await dp.start_polling(
        bot,
        config=config,
        storage=storage,
        hsc_client=hsc_client,
    )


if __name__ == "__main__":
    asyncio.run(main())

