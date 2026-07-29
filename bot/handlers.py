from __future__ import annotations

import asyncio
import html

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, LabeledPrice, Message, PreCheckoutQuery

from bot.config import Config
from bot.formatters import filter_line, format_pack_results, format_search_result, split_message
from bot.hsc_client import HscClient, HscClientError, SearchResult
from bot.plate_image import generate_plate_image
from bot.hsc_data import region_name, tsc_title, vehicle_title
from bot.keyboards import (
    BTN_BUY,
    BTN_CANCEL,
    BTN_HELP,
    BTN_HUNT,
    BTN_PACK,
    BTN_SEARCH,
    BTN_SELL,
    back_to_main_keyboard,
    cancel_hunt_keyboard,
    cancel_reply_keyboard,
    listing_photo_keyboard,
    main_menu_keyboard,
    region_keyboard,
    repeat_search_keyboard,
    tsc_keyboard,
    vehicle_keyboard,
)
from bot.storage import Hunt, Listing, Storage
from bot.utils import ValidationError, expand_pack_patterns, normalize_number


router = Router()

SEARCH_TEXTS = {BTN_SEARCH, "\u041f\u043e\u0448\u0443\u043a \u043d\u043e\u043c\u0435\u0440\u0456\u0432 \u043f\u043e \u0431\u0430\u0437\u0456"}
PACK_TEXTS = {BTN_PACK, "\u041f\u043e\u0448\u0443\u043a \u043f\u0430\u043a\u043e\u043c"}
HUNT_TEXTS = {BTN_HUNT, "\u041f\u043e\u043b\u044e\u0432\u0430\u043d\u043d\u044f \u043d\u0430 \u043d\u043e\u043c\u0435\u0440"}
SELL_TEXTS = {BTN_SELL, "\U0001f4b0 \u0420\u043e\u0437\u043c\u0456\u0441\u0442\u0438\u0442\u0438 \u043d\u043e\u043c\u0435\u0440 \u043d\u0430 \u043f\u0440\u043e\u0434\u0430\u0436", "\u0420\u043e\u0437\u043c\u0456\u0441\u0442\u0438\u0442\u0438 \u043d\u043e\u043c\u0435\u0440 \u043d\u0430 \u043f\u0440\u043e\u0434\u0430\u0436"}
BUY_TEXTS = {BTN_BUY}
HELP_TEXTS = {BTN_HELP, "\u0414\u043e\u043f\u043e\u043c\u043e\u0433\u0430"}
CANCEL_TEXTS = {BTN_CANCEL, "\u0421\u043a\u0430\u0441\u0443\u0432\u0430\u0442\u0438"}


class FormStates(StatesGroup):
    number = State()
    pack_patterns = State()
    hunt_number = State()
    listing_number = State()
    listing_price = State()
    listing_contact = State()
    listing_description = State()
    listing_photo_choice = State()
    listing_photo_upload = State()


HELP_TEXT = """
\u2139\ufe0f <b>\u042f\u043a \u043a\u043e\u0440\u0438\u0441\u0442\u0443\u0432\u0430\u0442\u0438\u0441\u044f \u0431\u043e\u0442\u043e\u043c</b>

\U0001f50e <b>\u041f\u043e\u0448\u0443\u043a \u043d\u043e\u043c\u0435\u0440\u0456\u0432 \u043f\u043e \u0431\u0430\u0437\u0456</b>
1. \u041e\u0431\u0435\u0440\u0438 \u043e\u0431\u043b\u0430\u0441\u0442\u044c, \u0422\u0421\u0426 \u0456 \u0442\u0438\u043f \u0442\u0440\u0430\u043d\u0441\u043f\u043e\u0440\u0442\u0443.
2. \u0412\u0432\u0435\u0434\u0438 1-4 \u0446\u0438\u0444\u0440\u0438. \u041d\u0430\u043f\u0440\u0438\u043a\u043b\u0430\u0434: <code>6006</code>.

\U0001f4e6 <b>\u041f\u043e\u0448\u0443\u043a \u043f\u0430\u043a\u043e\u043c</b>
\u041f\u0440\u0438\u043a\u043b\u0430\u0434\u0438: <code>1001-9009</code>, <code>0100-0900</code>.

\U0001f3af <b>\u041f\u043e\u043b\u044e\u0432\u0430\u043d\u043d\u044f \u043d\u0430 \u043d\u043e\u043c\u0435\u0440</b>
\u042f\u043a\u0449\u043e \u043d\u043e\u043c\u0435\u0440\u0430 \u0437\u0430\u0440\u0430\u0437 \u043d\u0435\u043c\u0430\u0454, \u0431\u043e\u0442 \u0431\u0443\u0434\u0435 \u043f\u0435\u0440\u0435\u0432\u0456\u0440\u044f\u0442\u0438 \u0439\u043e\u0433\u043e \u0440\u0430\u0437 \u043d\u0430 \u0433\u043e\u0434\u0438\u043d\u0443.
""".strip()


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("\U0001f44b \u041f\u0440\u0438\u0432\u0456\u0442! \u041c\u0435\u043d\u044e \u0437\u0430\u0432\u0436\u0434\u0438 \u0431\u0443\u0434\u0435 \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())

@router.message(F.text.in_(SEARCH_TEXTS))
async def search_from_reply_menu(message: Message, state: FSMContext) -> None:
    await _start_mode_from_message(message, state, "search")


@router.message(F.text.in_(PACK_TEXTS))
async def pack_from_reply_menu(message: Message, state: FSMContext) -> None:
    await _start_mode_from_message(message, state, "pack")


@router.message(F.text.in_(HUNT_TEXTS))
async def hunt_from_reply_menu(message: Message, state: FSMContext, storage: Storage) -> None:
    if message.from_user:
        active = await storage.get_active_hunt_for_user(message.from_user.id)
        if active:
            await state.clear()
            await message.answer(
                "\U0001f3af \u0423 \u0442\u0435\u0431\u0435 \u0432\u0436\u0435 \u0454 \u0430\u043a\u0442\u0438\u0432\u043d\u0430 \u0437\u0430\u044f\u0432\u043a\u0430:\n\n" + _format_hunt(active),
                reply_markup=cancel_hunt_keyboard(active.id),
            )
            return
    await _start_mode_from_message(message, state, "hunt")




@router.message(F.text.startswith("💰"))
@router.message(F.text.in_(SELL_TEXTS))
async def sell_from_reply_menu(message: Message, state: FSMContext, config: Config) -> None:
    await state.clear()
    if not config.listing_channel_id:
        await message.answer(
            "\u041a\u0430\u043d\u0430\u043b \u0434\u043b\u044f \u043e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u044c \u0449\u0435 \u043d\u0435 \u043d\u0430\u043b\u0430\u0448\u0442\u043e\u0432\u0430\u043d\u0438\u0439. \u0414\u043e\u0434\u0430\u0439 LISTING_CHANNEL_ID \u0443 .env \u0456 \u043f\u0435\u0440\u0435\u0437\u0430\u043f\u0443\u0441\u0442\u0438 \u0431\u043e\u0442\u0430.",
            reply_markup=main_menu_keyboard(),
        )
        return
    await state.set_state(FormStates.listing_number)
    await message.answer(
        "\u0420\u043e\u0437\u043c\u0456\u0449\u0435\u043d\u043d\u044f \u043d\u043e\u043c\u0435\u0440\u0430 \u043d\u0430 \u043f\u0440\u043e\u0434\u0430\u0436\n\n\u041a\u0440\u043e\u043a 1\n\u0412\u0432\u0435\u0434\u0438 \u043d\u043e\u043c\u0435\u0440\u043d\u0438\u0439 \u0437\u043d\u0430\u043a \u043f\u043e\u0432\u043d\u0456\u0441\u0442\u044e. \u041d\u0430\u043f\u0440\u0438\u043a\u043b\u0430\u0434: AA6006AA",
        reply_markup=cancel_reply_keyboard(),
    )


@router.message(F.text.in_(BUY_TEXTS))
async def buy_from_reply_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "\U0001F6D2 \u041a\u0443\u043f\u0438\u0442\u0438 \u043d\u043e\u043c\u0435\u0440 \u043c\u043e\u0436\u043d\u0430 \u0437\u0430 \u0437\u0430\u044f\u0432\u043a\u0430\u043c\u0438 \u0432 \u043d\u0430\u0448\u043e\u043c\u0443 Telegram-\u0431\u043e\u0442\u0456 @rozumplates",
        reply_markup=main_menu_keyboard(),
    )

@router.message(F.text.in_(HELP_TEXTS))
async def help_from_reply_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(HELP_TEXT, reply_markup=main_menu_keyboard())


@router.message(F.text.in_(CANCEL_TEXTS))
async def cancel_from_reply_keyboard(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("\u2705 \u0421\u043a\u0430\u0441\u043e\u0432\u0430\u043d\u043e. \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())

@router.callback_query(F.data == "menu:back")
async def back_to_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await _safe_callback_answer(call, "\u0421\u043a\u0430\u0441\u043e\u0432\u0430\u043d\u043e")
    await _edit_or_answer(call, "\U0001F3E0 \u041e\u043a, \u043f\u043e\u0432\u0435\u0440\u043d\u0443\u043b\u0438\u0441\u044f \u0443 \u043c\u0435\u043d\u044e.")
    await _send_main_reply_keyboard(call)


@router.callback_query(F.data == "menu:help")
async def help_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await _safe_callback_answer(call)
    await _edit_or_answer(call, HELP_TEXT, reply_markup=back_to_main_keyboard())


@router.callback_query(F.data.in_({"menu:search", "menu:pack", "menu:hunt"}))
async def start_mode(call: CallbackQuery, state: FSMContext, storage: Storage) -> None:
    await _safe_callback_answer(call)
    mode = call.data.split(":", 1)[1]

    if mode == "hunt" and call.from_user:
        active = await storage.get_active_hunt_for_user(call.from_user.id)
        if active:
            await _edit_or_answer(
                call,
                "\U0001f3af \u0423 \u0442\u0435\u0431\u0435 \u0432\u0436\u0435 \u0454 \u0430\u043a\u0442\u0438\u0432\u043d\u0430 \u0437\u0430\u044f\u0432\u043a\u0430:\n\n" + _format_hunt(active),
                reply_markup=cancel_hunt_keyboard(active.id),
            )
            return

    await state.clear()
    await state.update_data(mode=mode)
    await _send_cancel_reply_keyboard(call)
    await _edit_or_answer(
        call,
        f"{_mode_title(mode)}\n\n\u041a\u0440\u043e\u043a 1\n\n<b>\u041e\u0431\u0435\u0440\u0438 \u043e\u0431\u043b\u0430\u0441\u0442\u044c</b> \U0001f447",
        reply_markup=region_keyboard(mode),
    )

@router.callback_query(F.data.startswith("rpage:"))
async def paginate_regions(call: CallbackQuery) -> None:
    await _safe_callback_answer(call)
    _, mode, page_raw = call.data.split(":")
    await _edit_or_answer(
        call,
        f"{_mode_title(mode)}\n\n\u041a\u0440\u043e\u043a 1\n\n<b>\u041e\u0431\u0435\u0440\u0438 \u043e\u0431\u043b\u0430\u0441\u0442\u044c</b> \U0001f447",
        reply_markup=region_keyboard(mode, int(page_raw)),
    )

@router.callback_query(F.data.startswith("region:"))
async def choose_region(call: CallbackQuery, state: FSMContext) -> None:
    await _safe_callback_answer(call)
    _, mode, region_id = call.data.split(":")
    await state.update_data(mode=mode, region_id=region_id)
    await _edit_or_answer(
        call,
        f"\u2705 \u041e\u0431\u043b\u0430\u0441\u0442\u044c: <b>{html.escape(region_name(region_id))}</b>\n\n\u041a\u0440\u043e\u043a 2\n\n<b>\u041e\u0431\u0435\u0440\u0438 \u0422\u0421\u0426</b> \U0001f447",
        reply_markup=tsc_keyboard(mode, region_id),
    )

@router.callback_query(F.data.startswith("tpage:"))
async def paginate_tsc(call: CallbackQuery) -> None:
    await _safe_callback_answer(call)
    _, mode, region_id, page_raw = call.data.split(":")
    await _edit_or_answer(
        call,
        f"\u2705 \u041e\u0431\u043b\u0430\u0441\u0442\u044c: <b>{html.escape(region_name(region_id))}</b>\n\n\u041a\u0440\u043e\u043a 2\n\n<b>\u041e\u0431\u0435\u0440\u0438 \u0422\u0421\u0426</b> \U0001f447",
        reply_markup=tsc_keyboard(mode, region_id, int(page_raw)),
    )

@router.callback_query(F.data.startswith("tsc:"))
async def choose_tsc(call: CallbackQuery, state: FSMContext) -> None:
    await _safe_callback_answer(call)
    _, mode, region_id, tsc_code = call.data.split(":")
    await state.update_data(mode=mode, region_id=region_id, tsc_code=tsc_code)
    await _edit_or_answer(
        call,
        f"\u2705 \u0422\u0421\u0426: <b>{html.escape(tsc_title(tsc_code))}</b>\n\n\u041a\u0440\u043e\u043a 3\n\n<b>\u041e\u0431\u0435\u0440\u0438 \u0442\u0438\u043f \u0442\u0440\u0430\u043d\u0441\u043f\u043e\u0440\u0442\u0443</b> \U0001f447",
        reply_markup=vehicle_keyboard(mode),
    )

@router.callback_query(F.data.startswith("veh:"))
async def choose_vehicle(call: CallbackQuery, state: FSMContext) -> None:
    await _safe_callback_answer(call)
    _, mode, vehicle_type = call.data.split(":", 2)
    await state.update_data(mode=mode, vehicle_type=vehicle_type)

    if mode == "search":
        await state.set_state(FormStates.number)
        text = "\U0001f522 \u0412\u0432\u0435\u0434\u0438 \u043a\u043e\u043c\u0431\u0456\u043d\u0430\u0446\u0456\u044e \u043d\u043e\u043c\u0435\u0440\u0430: 1-4 \u0446\u0438\u0444\u0440\u0438.\n\u041d\u0430\u043f\u0440\u0438\u043a\u043b\u0430\u0434: <code>6006</code> \u0430\u0431\u043e <code>007</code>."
    elif mode == "pack":
        await state.set_state(FormStates.pack_patterns)
        text = (
            "\U0001f4e6 \u0412\u0432\u0435\u0434\u0438 \u0448\u0430\u0431\u043b\u043e\u043d\u0438 \u0434\u043b\u044f \u043f\u0430\u043a\u043e\u0432\u043e\u0433\u043e \u043f\u043e\u0448\u0443\u043a\u0443.\n\n"
            "\u041f\u0440\u0438\u043a\u043b\u0430\u0434\u0438:\n"
            "<code>1001-9009</code>\n"
            "<code>0100-0900 0010-0090</code>"
        )
    else:
        await state.set_state(FormStates.hunt_number)
        text = (
            "\U0001f3af \u0412\u0432\u0435\u0434\u0438 \u043a\u043e\u043c\u0431\u0456\u043d\u0430\u0446\u0456\u044e \u0434\u043b\u044f \u043f\u043e\u043b\u044e\u0432\u0430\u043d\u043d\u044f: 1-4 \u0446\u0438\u0444\u0440\u0438.\n"
            "\u042f\u043a\u0449\u043e \u0437\u0430\u0440\u0430\u0437 \u0457\u0457 \u043d\u0435\u043c\u0430\u0454, \u0431\u043e\u0442 \u0431\u0443\u0434\u0435 \u043f\u0435\u0440\u0435\u0432\u0456\u0440\u044f\u0442\u0438 \u0440\u0430\u0437 \u043d\u0430 \u0433\u043e\u0434\u0438\u043d\u0443 \u23f0"
        )

    await _edit_or_answer(call, text, reply_markup=back_to_main_keyboard())

@router.callback_query(F.data.startswith("repeat:"))
async def repeat_search(call: CallbackQuery, state: FSMContext) -> None:
    await _safe_callback_answer(call)
    _, region_id, tsc_code, vehicle_type = call.data.split(":", 3)
    await state.clear()
    await state.update_data(
        mode="search",
        region_id=region_id,
        tsc_code=tsc_code,
        vehicle_type=vehicle_type,
    )
    await state.set_state(FormStates.number)
    await _send_cancel_reply_keyboard(call)
    await _edit_or_answer(
        call,
        "\U0001f501 \u0424\u0456\u043b\u044c\u0442\u0440\u0438 \u0437\u0431\u0435\u0440\u0435\u0436\u0435\u043d\u043e:\n"
        f"{filter_line(region_id, tsc_code, vehicle_type)}\n\n"
        "\u0412\u0432\u0435\u0434\u0438 \u043d\u043e\u0432\u0443 \u043a\u043e\u043c\u0431\u0456\u043d\u0430\u0446\u0456\u044e \u043d\u043e\u043c\u0435\u0440\u0430 \u270d\ufe0f",
        reply_markup=back_to_main_keyboard(),
    )




@router.message(FormStates.listing_number)
async def listing_number(message: Message, state: FSMContext) -> None:
    try:
        number = _validate_listing_field(message.text, field="number", max_len=24)
    except ValidationError as exc:
        await message.answer(f"\u26a0\ufe0f {html.escape(str(exc))}", reply_markup=cancel_reply_keyboard())
        return

    await state.update_data(listing_number=number.upper())
    await state.set_state(FormStates.listing_price)
    await message.answer(
        "\u041a\u0440\u043e\u043a 2\n\u0412\u0432\u0435\u0434\u0438 \u0446\u0456\u043d\u0443 \u043f\u0440\u043e\u0434\u0430\u0436\u0443. \u041d\u0430\u043f\u0440\u0438\u043a\u043b\u0430\u0434: 25000 \u0433\u0440\u043d",
        reply_markup=cancel_reply_keyboard(),
    )


@router.message(FormStates.listing_price)
async def listing_price(message: Message, state: FSMContext) -> None:
    try:
        price_text = _validate_listing_field(message.text, field="price", max_len=40)
    except ValidationError as exc:
        await message.answer(f"\u26a0\ufe0f {html.escape(str(exc))}", reply_markup=cancel_reply_keyboard())
        return

    await state.update_data(listing_price=price_text)
    await state.set_state(FormStates.listing_contact)
    await message.answer(
        "\u041a\u0440\u043e\u043a 3\n\u0412\u0432\u0435\u0434\u0438 \u043a\u043e\u043d\u0442\u0430\u043a\u0442 \u0434\u043b\u044f \u043f\u043e\u043a\u0443\u043f\u0446\u044f: \u0442\u0435\u043b\u0435\u0444\u043e\u043d \u0430\u0431\u043e @username.",
        reply_markup=cancel_reply_keyboard(),
    )


@router.message(FormStates.listing_contact)
async def listing_contact(message: Message, state: FSMContext) -> None:
    try:
        contact = _validate_listing_field(message.text, field="contact", max_len=80)
    except ValidationError as exc:
        await message.answer(f"\u26a0\ufe0f {html.escape(str(exc))}", reply_markup=cancel_reply_keyboard())
        return

    await state.update_data(listing_contact=contact)
    await state.set_state(FormStates.listing_description)
    await message.answer(
        "\u041a\u0440\u043e\u043a 4\n\u0414\u043e\u0434\u0430\u0439 \u043a\u043e\u0440\u043e\u0442\u043a\u0438\u0439 \u043e\u043f\u0438\u0441 \u0430\u0431\u043e \u043d\u0430\u043f\u0438\u0448\u0438 '-' \u0449\u043e\u0431 \u043f\u0440\u043e\u043f\u0443\u0441\u0442\u0438\u0442\u0438.",
        reply_markup=cancel_reply_keyboard(),
    )


@router.message(FormStates.listing_description)
async def listing_description(
    message: Message,
    state: FSMContext,
    storage: Storage,
    config: Config,
) -> None:
    if not message.from_user:
        await state.clear()
        await message.answer("\u041d\u0435 \u0431\u0430\u0447\u0443 \u043a\u043e\u0440\u0438\u0441\u0442\u0443\u0432\u0430\u0447\u0430 Telegram. \u0421\u043f\u0440\u043e\u0431\u0443\u0439 \u0449\u0435 \u0440\u0430\u0437.", reply_markup=main_menu_keyboard())
        return
    if not config.listing_channel_id:
        await state.clear()
        await message.answer(
            "\u041a\u0430\u043d\u0430\u043b \u0434\u043b\u044f \u043e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u044c \u043d\u0435 \u043d\u0430\u043b\u0430\u0448\u0442\u043e\u0432\u0430\u043d\u0438\u0439. \u041e\u043f\u043b\u0430\u0442\u0443 \u043d\u0435 \u0441\u0442\u0432\u043e\u0440\u044e\u044e.",
            reply_markup=main_menu_keyboard(),
        )
        return

    description = _clean_optional_listing_description(message.text)
    await state.update_data(listing_description=description)
    await state.set_state(FormStates.listing_photo_choice)
    await message.answer(
        "Крок 5\nОбери фото для поста: можна надіслати своє фото номера або згенерувати картинку з введеного номера.",
        reply_markup=listing_photo_keyboard(),
    )



@router.callback_query(F.data == "listing_photo:upload")
async def listing_photo_upload_choice(call: CallbackQuery, state: FSMContext) -> None:
    await _safe_callback_answer(call)
    await state.set_state(FormStates.listing_photo_upload)
    await _edit_or_answer(
        call,
        "Крок 5\nНадішли фото номерного знака одним повідомленням.",
        reply_markup=back_to_main_keyboard(),
    )


@router.callback_query(F.data == "listing_photo:generate")
async def listing_photo_generate_choice(
    call: CallbackQuery,
    state: FSMContext,
    storage: Storage,
    config: Config,
) -> None:
    await _safe_callback_answer(call)
    if not call.message:
        return
    await _finish_listing_setup(
        call.message,
        state,
        storage,
        config,
        user_id=call.from_user.id,
        username=call.from_user.username,
        image_mode="generated",
    )


@router.message(FormStates.listing_photo_choice, F.photo)
@router.message(FormStates.listing_photo_upload, F.photo)
async def listing_photo_received(
    message: Message,
    state: FSMContext,
    storage: Storage,
    config: Config,
) -> None:
    if not message.from_user:
        await state.clear()
        await message.answer("Не бачу користувача Telegram. Спробуй ще раз.", reply_markup=main_menu_keyboard())
        return

    photo_file_id = message.photo[-1].file_id
    await _finish_listing_setup(
        message,
        state,
        storage,
        config,
        user_id=message.from_user.id,
        username=message.from_user.username,
        image_mode="uploaded",
        photo_file_id=photo_file_id,
    )



@router.message(FormStates.listing_photo_choice)
async def listing_photo_choice_invalid(message: Message) -> None:
    await message.answer(
        "Обери кнопку: додати своє фото або згенерувати картинку з номера. Якщо хочеш додати фото, можеш просто надіслати його сюди.",
        reply_markup=listing_photo_keyboard(),
    )

@router.message(FormStates.listing_photo_upload)
async def listing_photo_invalid(message: Message) -> None:
    await message.answer("Надішли саме фото номерного знака або скасуй дію.", reply_markup=cancel_reply_keyboard())

@router.pre_checkout_query()
async def process_listing_pre_checkout(query: PreCheckoutQuery, storage: Storage) -> None:
    listing_id = _listing_id_from_payload(query.invoice_payload)
    if listing_id is None:
        await query.answer(ok=False, error_message="\u041e\u043f\u043b\u0430\u0442\u0443 \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e. \u0421\u0442\u0432\u043e\u0440\u0438 \u043e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u043d\u044f \u0449\u0435 \u0440\u0430\u0437.")
        return

    listing = await storage.get_listing(listing_id)
    if not listing or listing.status != "pending_payment":
        await query.answer(ok=False, error_message="\u041e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u043d\u044f \u0432\u0436\u0435 \u043e\u043f\u043b\u0430\u0447\u0435\u043d\u0435 \u0430\u0431\u043e \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0435.")
        return

    await query.answer(ok=True)


@router.message(F.successful_payment)
async def process_listing_payment(
    message: Message,
    state: FSMContext,
    storage: Storage,
    config: Config,
) -> None:
    payment = message.successful_payment
    if not payment:
        return

    listing_id = _listing_id_from_payload(payment.invoice_payload)
    if listing_id is None:
        return

    listing = await storage.get_listing(listing_id)
    if not listing:
        await message.answer("\u041e\u043f\u043b\u0430\u0442\u0443 \u043e\u0442\u0440\u0438\u043c\u0430\u043d\u043e, \u0430\u043b\u0435 \u043e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u043d\u044f \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e. \u041d\u0430\u043f\u0438\u0448\u0438 \u0432 \u043f\u0456\u0434\u0442\u0440\u0438\u043c\u043a\u0443.", reply_markup=main_menu_keyboard())
        return

    await storage.mark_listing_paid(listing.id, payment.telegram_payment_charge_id)
    listing = await storage.get_listing(listing.id)
    if not listing:
        return

    if await _publish_listing_to_channel(message, storage, config, listing):
        await state.clear()
        await message.answer("\u041e\u043f\u043b\u0430\u0442\u0443 \u043e\u0442\u0440\u0438\u043c\u0430\u043d\u043e. \u041e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u043d\u044f \u043e\u043f\u0443\u0431\u043b\u0456\u043a\u043e\u0432\u0430\u043d\u043e \u0432 \u043a\u0430\u043d\u0430\u043b\u0456.", reply_markup=main_menu_keyboard())

@router.message(FormStates.number)
async def search_number(message: Message, state: FSMContext, hsc_client: HscClient) -> None:
    data = await state.get_data()
    try:
        number = normalize_number(message.text or "")
    except ValidationError as exc:
        await message.answer(f"\u26a0\ufe0f {html.escape(str(exc))}", reply_markup=cancel_reply_keyboard())
        return

    wait_message = await message.answer("\U0001f50e \u0428\u0443\u043a\u0430\u044e \u043d\u043e\u043c\u0435\u0440 \u0443 \u0431\u0430\u0437\u0456 HSC...")
    try:
        result = await hsc_client.search(
            region_id=data["region_id"],
            tsc_code=data["tsc_code"],
            vehicle_type=data["vehicle_type"],
            number=number,
        )
    except HscClientError as exc:
        await state.clear()
        await _safe_edit(wait_message, f"\u26a0\ufe0f \u041d\u0435 \u0432\u0434\u0430\u043b\u043e\u0441\u044f \u043f\u0435\u0440\u0435\u0432\u0456\u0440\u0438\u0442\u0438 HSC:\n{html.escape(str(exc))}")
        await message.answer("\U0001f3e0 \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())
        return
    except Exception as exc:
        await state.clear()
        await _safe_edit(wait_message, f"\u26a0\ufe0f \u041d\u0435\u043e\u0447\u0456\u043a\u0443\u0432\u0430\u043d\u0430 \u043f\u043e\u043c\u0438\u043b\u043a\u0430 \u043f\u043e\u0448\u0443\u043a\u0443: {html.escape(str(exc))}")
        await message.answer("\U0001f3e0 \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())
        return

    await state.clear()
    await _safe_edit(
        wait_message,
        format_search_result(result),
        reply_markup=repeat_search_keyboard(result.region_id, result.tsc_code, result.vehicle_type),
    )
    await message.answer("\U0001f3e0 \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())


@router.message(FormStates.pack_patterns)
async def search_pack(message: Message, state: FSMContext, config: Config, hsc_client: HscClient) -> None:
    data = await state.get_data()
    try:
        numbers = expand_pack_patterns(message.text or "", max_count=config.pack_max_combinations)
    except ValidationError as exc:
        await message.answer(f"\u26a0\ufe0f {html.escape(str(exc))}", reply_markup=cancel_reply_keyboard())
        return

    wait_message = await message.answer(f"\U0001f4e6 \u041f\u0435\u0440\u0435\u0432\u0456\u0440\u044f\u044e {len(numbers)} \u043a\u043e\u043c\u0431\u0456\u043d\u0430\u0446\u0456\u0439... \u0426\u0435 \u043c\u043e\u0436\u0435 \u0437\u0430\u0439\u043d\u044f\u0442\u0438 \u0442\u0440\u043e\u0445\u0438 \u0447\u0430\u0441\u0443 \u23f3")
    results: list[SearchResult] = []

    try:
        for index, number in enumerate(numbers, start=1):
            result = await hsc_client.search(
                region_id=data["region_id"],
                tsc_code=data["tsc_code"],
                vehicle_type=data["vehicle_type"],
                number=number,
            )
            results.append(result)
            if index < len(numbers):
                await asyncio.sleep(config.pack_delay_seconds)
    except HscClientError as exc:
        await state.clear()
        await _safe_edit(wait_message, f"\u26a0\ufe0f \u041f\u043e\u0448\u0443\u043a \u0437\u0443\u043f\u0438\u043d\u0438\u0432\u0441\u044f:\n{html.escape(str(exc))}")
        await message.answer("\U0001f3e0 \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())
        return
    except Exception as exc:
        await state.clear()
        await _safe_edit(wait_message, f"\u26a0\ufe0f \u041d\u0435\u043e\u0447\u0456\u043a\u0443\u0432\u0430\u043d\u0430 \u043f\u043e\u043c\u0438\u043b\u043a\u0430 \u043f\u0430\u043a\u043e\u0432\u043e\u0433\u043e \u043f\u043e\u0448\u0443\u043a\u0443: {html.escape(str(exc))}")
        await message.answer("\U0001f3e0 \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())
        return

    await state.clear()
    await _safe_edit(wait_message, "\u2705 \u041f\u043e\u0448\u0443\u043a \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u043e.")
    for chunk in split_message(format_pack_results(results)):
        await message.answer(chunk, reply_markup=main_menu_keyboard())


@router.message(FormStates.hunt_number)
async def create_hunt(
    message: Message,
    state: FSMContext,
    storage: Storage,
    hsc_client: HscClient,
) -> None:
    if not message.from_user:
        await message.answer("\u26a0\ufe0f \u041d\u0435 \u0431\u0430\u0447\u0443 \u043a\u043e\u0440\u0438\u0441\u0442\u0443\u0432\u0430\u0447\u0430 Telegram. \u0421\u043f\u0440\u043e\u0431\u0443\u0439 \u0449\u0435 \u0440\u0430\u0437.", reply_markup=main_menu_keyboard())
        return

    data = await state.get_data()
    try:
        number = normalize_number(message.text or "")
    except ValidationError as exc:
        await message.answer(f"\u26a0\ufe0f {html.escape(str(exc))}", reply_markup=cancel_reply_keyboard())
        return

    active = await storage.get_active_hunt_for_user(message.from_user.id)
    if active:
        await state.clear()
        await message.answer(
                "\U0001f3af \u0423 \u0442\u0435\u0431\u0435 \u0432\u0436\u0435 \u0454 \u0430\u043a\u0442\u0438\u0432\u043d\u0430 \u0437\u0430\u044f\u0432\u043a\u0430:\n\n" + _format_hunt(active),
            reply_markup=cancel_hunt_keyboard(active.id),
        )
        return

    wait_message = await message.answer("\U0001f50e \u041f\u0435\u0440\u0435\u0432\u0456\u0440\u044f\u044e, \u0447\u0438 \u043d\u043e\u043c\u0435\u0440 \u0443\u0436\u0435 \u0454 \u0437\u0430\u0440\u0430\u0437...")
    try:
        result = await hsc_client.search(
            region_id=data["region_id"],
            tsc_code=data["tsc_code"],
            vehicle_type=data["vehicle_type"],
            number=number,
        )
    except HscClientError as exc:
        result = None
        await _safe_edit(
            wait_message,
            "\u26a0\ufe0f \u0417\u0430\u0440\u0430\u0437 HSC \u043d\u0435 \u0432\u0456\u0434\u043f\u043e\u0432\u0456\u0432 \u043d\u043e\u0440\u043c\u0430\u043b\u044c\u043d\u043e, \u0430\u043b\u0435 \u044f \u043c\u043e\u0436\u0443 \u043f\u043e\u0441\u0442\u0430\u0432\u0438\u0442\u0438 \u0437\u0430\u044f\u0432\u043a\u0443 \u0456 \u043f\u0435\u0440\u0435\u0432\u0456\u0440\u0438\u0442\u0438 \u043f\u0456\u0437\u043d\u0456\u0448\u0435.\n"
            f"\u041f\u0440\u0438\u0447\u0438\u043d\u0430: {html.escape(str(exc))}",
        )

    if result and result.records:
        await state.clear()
        await _safe_edit(wait_message, "\u2705 \u041d\u043e\u043c\u0435\u0440 \u0443\u0436\u0435 \u0454 \u0432 \u0431\u0430\u0437\u0456.")
        await message.answer(format_search_result(result), reply_markup=main_menu_keyboard())
        return

    hunt_id = await storage.create_hunt(
        user_id=message.from_user.id,
        chat_id=message.chat.id,
        region_id=data["region_id"],
        tsc_code=data["tsc_code"],
        vehicle_type=data["vehicle_type"],
        number=number,
    )
    await state.clear()
    text = (
        "\U0001f3af \u0417\u0430\u044f\u0432\u043a\u0443 \u0441\u0442\u0432\u043e\u0440\u0435\u043d\u043e.\n\n"
        f"\u041a\u043e\u043c\u0431\u0456\u043d\u0430\u0446\u0456\u044f: <b>{html.escape(number)}</b>\n"
        f"\u0424\u0456\u043b\u044c\u0442\u0440: {filter_line(data['region_id'], data['tsc_code'], data['vehicle_type'])}\n\n"
        "\u23f0 \u0411\u043e\u0442 \u043f\u0435\u0440\u0435\u0432\u0456\u0440\u044f\u0442\u0438\u043c\u0435 \u0440\u0430\u0437 \u043d\u0430 \u0433\u043e\u0434\u0438\u043d\u0443 \u0456 \u043d\u0430\u043f\u0438\u0448\u0435, \u043a\u043e\u043b\u0438 \u043d\u043e\u043c\u0435\u0440 \u0437'\u044f\u0432\u0438\u0442\u044c\u0441\u044f."
    )
    await message.answer(text, reply_markup=cancel_hunt_keyboard(hunt_id))
    await message.answer("\U0001f3e0 \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447", reply_markup=main_menu_keyboard())


@router.callback_query(F.data.startswith("hunt_cancel:"))
async def cancel_hunt(call: CallbackQuery, storage: Storage) -> None:
    await _safe_callback_answer(call, "\u0417\u0430\u044f\u0432\u043a\u0443 \u0441\u043a\u0430\u0441\u043e\u0432\u0430\u043d\u043e")
    _, hunt_id_raw = call.data.split(":")
    await storage.deactivate_hunt(int(hunt_id_raw))
    await _edit_or_answer(call, "\u2705 \u0417\u0430\u044f\u0432\u043a\u0443 \u0441\u043a\u0430\u0441\u043e\u0432\u0430\u043d\u043e.")
    await _send_main_reply_keyboard(call)


async def _start_mode_from_message(message: Message, state: FSMContext, mode: str) -> None:
    await state.clear()
    await state.update_data(mode=mode)
    await message.answer("\u0420\u0435\u0436\u0438\u043c \u0432\u0438\u0431\u043e\u0440\u0443 \u0443\u0432\u0456\u043c\u043a\u043d\u0435\u043d\u043e. \u0412\u043d\u0438\u0437\u0443 \u0437\u0430\u043b\u0438\u0448\u0438\u0432 \u0442\u0456\u043b\u044c\u043a\u0438 \u0441\u043a\u0430\u0441\u0443\u0432\u0430\u043d\u043d\u044f.", reply_markup=cancel_reply_keyboard())
    await message.answer(
        f"{_mode_title(mode)}\n\n\u041a\u0440\u043e\u043a 1\n\n<b>\u041e\u0431\u0435\u0440\u0438 \u043e\u0431\u043b\u0430\u0441\u0442\u044c</b> \U0001f447",
        reply_markup=region_keyboard(mode),
    )

async def _send_cancel_reply_keyboard(call: CallbackQuery) -> None:
    text = "\u0420\u0435\u0436\u0438\u043c \u0432\u0438\u0431\u043e\u0440\u0443 \u0443\u0432\u0456\u043c\u043a\u043d\u0435\u043d\u043e. \u0412\u043d\u0438\u0437\u0443 \u0437\u0430\u043b\u0438\u0448\u0438\u0432 \u0442\u0456\u043b\u044c\u043a\u0438 \u0441\u043a\u0430\u0441\u0443\u0432\u0430\u043d\u043d\u044f."
    if call.message:
        await call.message.answer(text, reply_markup=cancel_reply_keyboard())
    else:
        await call.bot.send_message(call.from_user.id, text, reply_markup=cancel_reply_keyboard())

async def _send_main_reply_keyboard(call: CallbackQuery) -> None:
    text = "\U0001f3e0 \u041e\u0441\u043d\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e \u0437\u043d\u0438\u0437\u0443 \U0001f447"
    if call.message:
        await call.message.answer(text, reply_markup=main_menu_keyboard())
    else:
        await call.bot.send_message(call.from_user.id, text, reply_markup=main_menu_keyboard())

async def _edit_or_answer(call: CallbackQuery, text: str, reply_markup=None) -> None:
    if call.message:
        try:
            await call.message.edit_text(text, reply_markup=reply_markup)
            return
        except TelegramBadRequest:
            pass
    await call.bot.send_message(call.from_user.id, text, reply_markup=reply_markup)


async def _safe_callback_answer(call: CallbackQuery, text: str | None = None) -> None:
    try:
        await call.answer(text)
    except TelegramBadRequest:
        pass


async def _safe_edit(message: Message, text: str, reply_markup=None) -> None:
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest:
        await message.answer(text, reply_markup=reply_markup)





async def _finish_listing_setup(
    message: Message,
    state: FSMContext,
    storage: Storage,
    config: Config,
    *,
    user_id: int,
    username: str | None,
    image_mode: str,
    photo_file_id: str | None = None,
) -> None:
    if not config.listing_channel_id:
        await state.clear()
        await message.answer(
            "Канал для оголошень не налаштований. Оплату не створюю.",
            reply_markup=main_menu_keyboard(),
        )
        return

    data = await state.get_data()
    try:
        listing_id = await storage.create_listing(
            user_id=user_id,
            chat_id=message.chat.id,
            number=data["listing_number"],
            price_text=data["listing_price"],
            contact=data["listing_contact"],
            description=data.get("listing_description"),
            image_mode=image_mode,
            photo_file_id=photo_file_id,
        )
    except KeyError:
        await state.clear()
        await message.answer("Дані оголошення загубилися. Почни розміщення ще раз.", reply_markup=main_menu_keyboard())
        return

    await state.clear()

    if _is_free_listing_admin_username(username, config):
        await storage.mark_listing_paid(listing_id, "admin_free")
        listing = await storage.get_listing(listing_id)
        if listing and await _publish_listing_to_channel(message, storage, config, listing):
            await message.answer("Готово. Адмін-публікацію розміщено без оплати.", reply_markup=main_menu_keyboard())
        return

    await _send_listing_invoice(message, listing_id, config)

def _validate_listing_field(value: str | None, *, field: str, max_len: int) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError("\u041f\u043e\u043b\u0435 \u043d\u0435 \u043c\u043e\u0436\u0435 \u0431\u0443\u0442\u0438 \u043f\u043e\u0440\u043e\u0436\u043d\u0456\u043c.")
    if len(cleaned) > max_len:
        raise ValidationError(f"\u041f\u043e\u043b\u0435 \u0437\u0430\u043d\u0430\u0434\u0442\u043e \u0434\u043e\u0432\u0433\u0435. \u041c\u0430\u043a\u0441\u0438\u043c\u0443\u043c {max_len} \u0441\u0438\u043c\u0432\u043e\u043b\u0456\u0432.")
    if field == "number" and len(cleaned) < 2:
        raise ValidationError("\u0412\u0432\u0435\u0434\u0438 \u043d\u043e\u043c\u0435\u0440\u043d\u0438\u0439 \u0437\u043d\u0430\u043a \u043f\u043e\u0432\u043d\u0456\u0441\u0442\u044e.")
    return cleaned


def _clean_optional_listing_description(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    if not cleaned or cleaned == "-":
        return None
    return cleaned[:500]


def _listing_payload(listing_id: int) -> str:
    return f"listing:{listing_id}"


def _listing_id_from_payload(payload: str | None) -> int | None:
    if not payload or not payload.startswith("listing:"):
        return None
    try:
        return int(payload.split(":", 1)[1])
    except ValueError:
        return None


def _is_free_listing_admin(message: Message, config: Config) -> bool:
    username = message.from_user.username if message.from_user else None
    return _is_free_listing_admin_username(username, config)


def _is_free_listing_admin_username(username: str | None, config: Config) -> bool:
    if not username:
        return False
    return username.lstrip("@").lower() in config.listing_free_admin_usernames


async def _send_listing_invoice(message: Message, listing_id: int, config: Config) -> None:
    await message.answer_invoice(
        title="\u0420\u043e\u0437\u043c\u0456\u0449\u0435\u043d\u043d\u044f \u043d\u043e\u043c\u0435\u0440\u0430 \u043d\u0430 \u043f\u0440\u043e\u0434\u0430\u0436",
        description="\u041e\u043f\u043b\u0430\u0442\u0430 \u043f\u0443\u0431\u043b\u0456\u043a\u0430\u0446\u0456\u0457 \u043e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u043d\u044f \u0432 Telegram-\u043a\u0430\u043d\u0430\u043b\u0456.",
        payload=_listing_payload(listing_id),
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label="\u041f\u0443\u0431\u043b\u0456\u043a\u0430\u0446\u0456\u044f \u043e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u043d\u044f", amount=config.listing_price_stars)],
    )


async def _publish_listing_to_channel(
    message: Message,
    storage: Storage,
    config: Config,
    listing: Listing,
) -> bool:
    if not config.listing_channel_id:
        await message.answer(
            "\u041a\u0430\u043d\u0430\u043b \u043d\u0435 \u043d\u0430\u043b\u0430\u0448\u0442\u043e\u0432\u0430\u043d\u0438\u0439, \u0442\u043e\u043c\u0443 \u043e\u0433\u043e\u043b\u043e\u0448\u0435\u043d\u043d\u044f \u0437\u0431\u0435\u0440\u0435\u0436\u0435\u043d\u043e \u044f\u043a \u043e\u043f\u043b\u0430\u0447\u0435\u043d\u0435.",
            reply_markup=main_menu_keyboard(),
        )
        return False

    try:
        caption = _format_listing_channel_post(listing)
        if listing.image_mode == "uploaded" and listing.photo_file_id:
            sent = await message.bot.send_photo(
                chat_id=config.listing_channel_id,
                photo=listing.photo_file_id,
                caption=caption,
            )
        else:
            image = BufferedInputFile(generate_plate_image(listing.number), filename=f"plate_{listing.id}.png")
            sent = await message.bot.send_photo(
                chat_id=config.listing_channel_id,
                photo=image,
                caption=caption,
            )
    except (TelegramBadRequest, TelegramForbiddenError) as exc:
        await storage.mark_listing_publication_failed(listing.id, str(exc))
        await message.answer(
            "Telegram \u043d\u0435 \u0434\u0430\u0432 \u043e\u043f\u0443\u0431\u043b\u0456\u043a\u0443\u0432\u0430\u0442\u0438 \u0432 \u043a\u0430\u043d\u0430\u043b. \u0414\u043e\u0434\u0430\u0439 \u0431\u043e\u0442\u0430 \u0432 \u043a\u0430\u043d\u0430\u043b \u044f\u043a \u0430\u0434\u043c\u0456\u043d\u0430 \u0437 \u043f\u0440\u0430\u0432\u043e\u043c \u043f\u0443\u0431\u043b\u0456\u043a\u0443\u0432\u0430\u0442\u0438 \u043f\u043e\u0441\u0442\u0438.",
            reply_markup=main_menu_keyboard(),
        )
        return False

    await storage.mark_listing_published(listing.id, sent.message_id)
    return True


def _format_listing_channel_post(listing: Listing) -> str:
    lines = [
        "\U0001F4B0 <b>\u041d\u043e\u043c\u0435\u0440\u043d\u0438\u0439 \u0437\u043d\u0430\u043a \u043d\u0430 \u043f\u0440\u043e\u0434\u0430\u0436</b>",
        "",
        f"\u041d\u043e\u043c\u0435\u0440: <b>{html.escape(listing.number)}</b>",
        f"\u0426\u0456\u043d\u0430: <b>{html.escape(listing.price_text)}</b>",
        f"\u041a\u043e\u043d\u0442\u0430\u043a\u0442: <b>{html.escape(listing.contact)}</b>",
    ]
    if listing.description:
        lines.extend(["", html.escape(listing.description)])
    return "\n".join(lines)

def _mode_title(mode: str) -> str:
    if mode == "search":
        return "\U0001f50e \u041f\u043e\u0448\u0443\u043a \u043d\u043e\u043c\u0435\u0440\u0456\u0432 \u043f\u043e \u0431\u0430\u0437\u0456"
    if mode == "pack":
        return "\U0001f4e6 \u041f\u043e\u0448\u0443\u043a \u043f\u0430\u043a\u043e\u043c"
    return "\U0001f3af \u041f\u043e\u043b\u044e\u0432\u0430\u043d\u043d\u044f \u043d\u0430 \u043d\u043e\u043c\u0435\u0440"


def _format_hunt(hunt: Hunt) -> str:
    last_checked = hunt.last_checked_at or "\u0449\u0435 \u043d\u0435 \u043f\u0435\u0440\u0435\u0432\u0456\u0440\u044f\u043b\u0430\u0441\u044c"
    return (
        f"\U0001f522 \u041a\u043e\u043c\u0431\u0456\u043d\u0430\u0446\u0456\u044f: <b>{html.escape(hunt.number)}</b>\n"
        f"\U0001f4cd \u041e\u0431\u043b\u0430\u0441\u0442\u044c: {html.escape(region_name(hunt.region_id))}\n"
        f"\U0001f3e2 \u0422\u0421\u0426: {html.escape(tsc_title(hunt.tsc_code))}\n"
        f"\U0001f698 \u0422\u0438\u043f: {html.escape(vehicle_title(hunt.vehicle_type))}\n"
        f"\u23f1 \u041e\u0441\u0442\u0430\u043d\u043d\u044f \u043f\u0435\u0440\u0435\u0432\u0456\u0440\u043a\u0430: {html.escape(last_checked)}"
    )
