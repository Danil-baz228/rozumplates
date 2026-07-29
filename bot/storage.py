from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone

import aiosqlite


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


async def _ensure_column(db: aiosqlite.Connection, table: str, column: str, definition: str) -> None:
    cursor = await db.execute(f"PRAGMA table_info({table})")
    rows = await cursor.fetchall()
    if column not in {str(row[1]) for row in rows}:
        await db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


@dataclass(frozen=True)
class Hunt:
    id: int
    user_id: int
    chat_id: int
    region_id: str
    tsc_code: str
    vehicle_type: str
    number: str
    active: bool
    created_at: str
    last_checked_at: str | None
    last_error: str | None


@dataclass(frozen=True)
class Listing:
    id: int
    user_id: int
    chat_id: int
    number: str
    price_text: str
    contact: str
    description: str | None
    image_mode: str
    photo_file_id: str | None
    status: str
    created_at: str
    paid_at: str | None
    published_at: str | None
    payment_charge_id: str | None
    published_message_id: int | None
    publication_error: str | None


class Storage:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    async def init(self) -> None:
        directory = os.path.dirname(self.db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS hunts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    chat_id INTEGER NOT NULL,
                    region_id TEXT NOT NULL,
                    tsc_code TEXT NOT NULL,
                    vehicle_type TEXT NOT NULL,
                    number TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    last_checked_at TEXT,
                    last_error TEXT
                )
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_hunts_active
                ON hunts(active, user_id)
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS listings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    chat_id INTEGER NOT NULL,
                    number TEXT NOT NULL,
                    price_text TEXT NOT NULL,
                    contact TEXT NOT NULL,
                    description TEXT,
                    image_mode TEXT NOT NULL DEFAULT 'generated',
                    photo_file_id TEXT,
                    status TEXT NOT NULL DEFAULT 'pending_payment',
                    created_at TEXT NOT NULL,
                    paid_at TEXT,
                    published_at TEXT,
                    payment_charge_id TEXT,
                    published_message_id INTEGER,
                    publication_error TEXT
                )
                """
            )
            await _ensure_column(db, "listings", "image_mode", "TEXT NOT NULL DEFAULT 'generated'")
            await _ensure_column(db, "listings", "photo_file_id", "TEXT")
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_listings_status
                ON listings(status, user_id)
                """
            )
            await db.commit()

    async def create_listing(
        self,
        *,
        user_id: int,
        chat_id: int,
        number: str,
        price_text: str,
        contact: str,
        description: str | None,
        image_mode: str,
        photo_file_id: str | None = None,
    ) -> int:
        now = utc_now_iso()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO listings(
                    user_id, chat_id, number, price_text, contact, description, image_mode, photo_file_id, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending_payment', ?)
                """,
                (user_id, chat_id, number, price_text, contact, description, image_mode, photo_file_id, now),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def get_listing(self, listing_id: int) -> Listing | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,))
            row = await cursor.fetchone()
            return self._row_to_listing(row) if row else None

    async def mark_listing_paid(self, listing_id: int, payment_charge_id: str | None) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE listings
                SET status = 'paid', paid_at = ?, payment_charge_id = ?
                WHERE id = ?
                """,
                (utc_now_iso(), payment_charge_id, listing_id),
            )
            await db.commit()

    async def mark_listing_published(self, listing_id: int, message_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE listings
                SET status = 'published', published_at = ?, published_message_id = ?, publication_error = NULL
                WHERE id = ?
                """,
                (utc_now_iso(), message_id, listing_id),
            )
            await db.commit()

    async def mark_listing_publication_failed(self, listing_id: int, error: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE listings
                SET status = 'paid', publication_error = ?
                WHERE id = ?
                """,
                (error, listing_id),
            )
            await db.commit()

    async def get_active_hunt_for_user(self, user_id: int) -> Hunt | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT * FROM hunts
                WHERE user_id = ? AND active = 1
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_id,),
            )
            row = await cursor.fetchone()
            return self._row_to_hunt(row) if row else None

    async def create_hunt(
        self,
        *,
        user_id: int,
        chat_id: int,
        region_id: str,
        tsc_code: str,
        vehicle_type: str,
        number: str,
    ) -> int:
        now = utc_now_iso()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO hunts(user_id, chat_id, region_id, tsc_code, vehicle_type, number, active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (user_id, chat_id, region_id, tsc_code, vehicle_type, number, now),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def list_active_hunts(self) -> list[Hunt]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT * FROM hunts
                WHERE active = 1
                ORDER BY id ASC
                """
            )
            rows = await cursor.fetchall()
            return [self._row_to_hunt(row) for row in rows]

    async def deactivate_hunt(self, hunt_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE hunts SET active = 0 WHERE id = ?", (hunt_id,))
            await db.commit()

    async def mark_checked(self, hunt_id: int, error: str | None = None) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE hunts
                SET last_checked_at = ?, last_error = ?
                WHERE id = ?
                """,
                (utc_now_iso(), error, hunt_id),
            )
            await db.commit()

    @staticmethod
    def _row_to_listing(row: aiosqlite.Row) -> Listing:
        return Listing(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            chat_id=int(row["chat_id"]),
            number=str(row["number"]),
            price_text=str(row["price_text"]),
            contact=str(row["contact"]),
            description=str(row["description"]) if row["description"] else None,
            image_mode=str(row["image_mode"]),
            photo_file_id=str(row["photo_file_id"]) if row["photo_file_id"] else None,
            status=str(row["status"]),
            created_at=str(row["created_at"]),
            paid_at=str(row["paid_at"]) if row["paid_at"] else None,
            published_at=str(row["published_at"]) if row["published_at"] else None,
            payment_charge_id=str(row["payment_charge_id"]) if row["payment_charge_id"] else None,
            published_message_id=int(row["published_message_id"]) if row["published_message_id"] else None,
            publication_error=str(row["publication_error"]) if row["publication_error"] else None,
        )

    @staticmethod
    def _row_to_hunt(row: aiosqlite.Row) -> Hunt:
        return Hunt(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            chat_id=int(row["chat_id"]),
            region_id=str(row["region_id"]),
            tsc_code=str(row["tsc_code"]),
            vehicle_type=str(row["vehicle_type"]),
            number=str(row["number"]),
            active=bool(row["active"]),
            created_at=str(row["created_at"]),
            last_checked_at=str(row["last_checked_at"]) if row["last_checked_at"] else None,
            last_error=str(row["last_error"]) if row["last_error"] else None,
        )
