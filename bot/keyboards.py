from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.hsc_data import REGIONS, VEHICLE_TYPES, tsc_options


BTN_SEARCH = "🔎 Пошук номерів по базі"
BTN_PACK = "📦 Пошук паком"
BTN_HUNT = "🎯 Полювання на номер"
BTN_SELL = "💰 Розмістити номер на продаж"
BTN_BUY = "🛒 Купити номер"
BTN_HELP = "ℹ️ Допомога"
BTN_CANCEL = "❌ Скасувати"

TSC_PER_PAGE = 8


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_SEARCH)],
            [KeyboardButton(text=BTN_PACK), KeyboardButton(text=BTN_HUNT)],
            [KeyboardButton(text=BTN_SELL)],
            [KeyboardButton(text=BTN_BUY)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Обери дію 👇",
    )


def cancel_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_CANCEL)]],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Можеш скасувати дію",
    )


def back_to_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🏠 У меню", callback_data="menu:back")]]
    )


def repeat_search_keyboard(region_id: str, tsc_code: str, vehicle_type: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔁 Перевірити ще раз",
                    callback_data=f"repeat:{region_id}:{tsc_code}:{vehicle_type}",
                )
            ],
            [InlineKeyboardButton(text="⚙️ Змінити фільтри", callback_data="menu:search")],
        ]
    )


def region_keyboard(mode: str, page: int = 0) -> InlineKeyboardMarkup:
    normal_regions = [region for region in REGIONS if region.name != "м. Київ"]
    kyiv = next((region for region in REGIONS if region.name == "м. Київ"), None)

    rows: list[list[InlineKeyboardButton]] = []
    current: list[InlineKeyboardButton] = []
    for region in normal_regions:
        current.append(InlineKeyboardButton(text=region.name, callback_data=f"region:{mode}:{region.id}"))
        if len(current) == 3:
            rows.append(current)
            current = []
    if current:
        rows.append(current)

    if kyiv:
        rows.append([InlineKeyboardButton(text="м. Київ", callback_data=f"region:{mode}:{kyiv.id}")])

    rows.append([InlineKeyboardButton(text="❌ Скасувати пошук", callback_data="menu:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def tsc_keyboard(mode: str, region_id: str, page: int = 0) -> InlineKeyboardMarkup:
    options = tsc_options(region_id)
    total_pages = max(1, (len(options) + TSC_PER_PAGE - 1) // TSC_PER_PAGE)
    page = max(0, min(page, total_pages - 1))
    start = page * TSC_PER_PAGE
    page_options = options[start : start + TSC_PER_PAGE]

    rows = [
        [InlineKeyboardButton(text=title, callback_data=f"tsc:{mode}:{region_id}:{code}")]
        for code, title in page_options
    ]

    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"tpage:{mode}:{region_id}:{page - 1}"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="Далі ➡️", callback_data=f"tpage:{mode}:{region_id}:{page + 1}"))
    if nav:
        rows.append(nav)

    rows.append([InlineKeyboardButton(text="🔄 Обрати область заново", callback_data=f"menu:{mode}")])
    rows.append([InlineKeyboardButton(text="❌ Скасувати пошук", callback_data="menu:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def vehicle_keyboard(mode: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"🚘 {vehicle.title}" if vehicle.value == "light_car_and_truck" else vehicle.title, callback_data=f"veh:{mode}:{vehicle.value}")]
        for vehicle in VEHICLE_TYPES
    ]
    rows.append([InlineKeyboardButton(text="❌ Скасувати пошук", callback_data="menu:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_hunt_keyboard(hunt_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Скасувати заявку", callback_data=f"hunt_cancel:{hunt_id}")],
            [InlineKeyboardButton(text="🏠 У меню", callback_data="menu:back")],
        ]
    )


def listing_photo_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📷 Додати своє фото", callback_data="listing_photo:upload")],
            [InlineKeyboardButton(text="🎨 Згенерувати з номера", callback_data="listing_photo:generate")],
            [InlineKeyboardButton(text="❌ Скасувати", callback_data="menu:back")],
        ]
    )
