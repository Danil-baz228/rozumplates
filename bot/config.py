from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_path: str = "data/bot.sqlite3"
    hunt_interval_seconds: int = 3600
    hsc_timeout_seconds: int = 35
    hsc_proxy_url: str | None = None
    pack_max_combinations: int = 40
    pack_delay_seconds: float = 0.8
    listing_price_stars: int = 20
    listing_channel_id: str | None = None
    listing_free_admin_usernames: tuple[str, ...] = ("danilbaz",)


def load_config() -> Config:
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is missing. Copy .env.example to .env and paste your Telegram bot token.")

    return Config(
        bot_token=bot_token,
        database_path=os.getenv("DATABASE_PATH", "data/bot.sqlite3"),
        hunt_interval_seconds=int(os.getenv("HUNT_INTERVAL_SECONDS", "3600")),
        hsc_timeout_seconds=int(os.getenv("HSC_TIMEOUT_SECONDS", "35")),
        hsc_proxy_url=os.getenv("HSC_PROXY_URL", "").strip() or None,
        pack_max_combinations=int(os.getenv("PACK_MAX_COMBINATIONS", "40")),
        pack_delay_seconds=float(os.getenv("PACK_DELAY_SECONDS", "0.8")),
        listing_price_stars=int(os.getenv("LISTING_PRICE_STARS", "20")),
        listing_channel_id=os.getenv("LISTING_CHANNEL_ID", "").strip() or None,
        listing_free_admin_usernames=tuple(
            username.strip().lstrip("@").lower()
            for username in os.getenv("LISTING_FREE_ADMIN_USERNAMES", "danilbaz").split(",")
            if username.strip()
        ),
    )

