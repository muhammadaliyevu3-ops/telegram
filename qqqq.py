import asyncio
import logging
import sqlite3
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

BOT_TOKEN = "8416913923:AAFh15CXbzLKGJKhjYWjvc_8Fg_Hvf6KIyQ"
ADMINS = {7960374079,6577593635} 
REQUIRED_CHANNEL = "@kino_time_kodli"
DB_NAME = "kino_bot.db"

logging.basicConfig(level=logging.INFO)

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher(storage=MemoryStorage())


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                full_name TEXT,
                username TEXT,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS movies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                caption TEXT,
                file_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def db_execute(query: str, params: tuple = ()):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute(query, params)
        conn.commit()
        return cur


def db_fetchone(query: str, params: tuple = ()):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute(query, params)
        return cur.fetchone()


def db_fetchall(query: str, params: tuple = ()):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute(query, params)
        return cur.fetchall()


def add_user(user_id: int, full_name: str, username: Optional[str]):
    db_execute("""
        INSERT OR IGNORE INTO users (user_id, full_name, username)
        VALUES (?, ?, ?)
    """, (user_id, full_name, username))


def get_user_count():
    row = db_fetchone("SELECT COUNT(*) FROM users")
    return row[0] if row else 0


def get_movie_count():
    row = db_fetchone("SELECT COUNT(*) FROM movies")
    return row[0] if row else 0


def get_movie_by_code(code: str):
    return db_fetchone("""
        SELECT id, code, title, caption, file_id, created_at, updated_at
        FROM movies
        WHERE code = ?
    """, (code,))


def get_all_movies(limit: int = 30):
    return db_fetchall("""
        SELECT id, code, title, created_at
        FROM movies
        ORDER BY id DESC
        LIMIT ?
    """, (limit,))


def create_movie(code: str, title: str, caption: str, file_id: str):
    db_execute("""
        INSERT INTO movies (code, title, caption, file_id)
        VALUES (?, ?, ?, ?)
    """, (code.strip(), title.strip(), caption.strip(), file_id))


def update_movie_title(movie_id: int, title: str):
    db_execute("""
        UPDATE movies
        SET title = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (title.strip(), movie_id))


def update_movie_code(movie_id: int, code: str):
    db_execute("""
        UPDATE movies
        SET code = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (code.strip(), movie_id))


def update_movie_caption(movie_id: int, caption: str):
    db_execute("""
        UPDATE movies
        SET caption = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (caption.strip(), movie_id))


def update_movie_file(movie_id: int, file_id: str):
    db_execute("""
        UPDATE movies
        SET file_id = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (file_id, movie_id))


def delete_movie(movie_id: int):
    db_execute("DELETE FROM movies WHERE id = ?", (movie_id,))


class AddMovieState(StatesGroup):
    code = State()
    title = State()
    caption = State()
    video = State()


class EditMovieSelectState(StatesGroup):
    code = State()


class EditMovieState(StatesGroup):
    title = State()
    code = State()
    caption = State()
    video = State()


def is_admin(user_id: int) -> bool:
    return user_id in ADMINS


def admin_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="➕ Kino qo'shish"),
        KeyboardButton(text="📊 Statistika"),
    )
    builder.row(
        KeyboardButton(text="🎬 Kinolar ro'yxati"),
        KeyboardButton(text="✏️ Kino tahrirlash"),
    )
    builder.row(
        KeyboardButton(text="🗑 Kino o'chirish"),
        KeyboardButton(text="❌ Bekor qilish"),
    )
    return builder.as_markup(resize_keyboard=True)


def user_subscribe_keyboard():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="📢 Kanalga obuna bo'lish",
            url="https://t.me/kino_time_kodli"
        )
    )
    builder.row(
        InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")
    )
    return builder.as_markup()


def movie_actions_keyboard(movie_id: int):
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✏️ Sarlavha", callback_data=f"edit_title:{movie_id}"),
        InlineKeyboardButton(text="🔢 Kod", callback_data=f"edit_code:{movie_id}")
    )
    builder.row(
        InlineKeyboardButton(text="📝 Izoh", callback_data=f"edit_caption:{movie_id}"),
        InlineKeyboardButton(text="🎥 Video", callback_data=f"edit_video:{movie_id}")
    )
    builder.row(
        InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"delete_movie:{movie_id}")
    )
    return builder.as_markup()


async def is_subscribed(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(REQUIRED_CHANNEL, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        print("Obuna tekshirishda xato:", e)
        return False


@dp.message(CommandStart())
async def start_handler(message: Message):
    add_user(message.from_user.id, message.from_user.full_name, message.from_user.username)

    if is_admin(message.from_user.id):
        await message.answer("Admin panelga xush kelibsiz", reply_markup=admin_keyboard())
    else:
        await message.answer(
            "Assalomu alaykum.\n\n"
            "Kino olish uchun kanalga obuna bo'ling va kino kodini yuboring."
        )


@dp.message(Command("id"))
async def my_id_handler(message: Message):
    await message.answer(f"Sizning ID raqamingiz: <code>{message.from_user.id}</code>")


@dp.message(F.text == "❌ Bekor qilish")
async def cancel_handler(message: Message, state: FSMContext):
    await state.clear()
    if is_admin(message.from_user.id):
        await message.answer("Bekor qilindi.", reply_markup=admin_keyboard())
    else:
        await message.answer("Bekor qilindi.", reply_markup=ReplyKeyboardRemove())


@dp.callback_query(F.data == "check_sub")
async def check_sub_handler(callback: CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.message.edit_text("Obuna tasdiqlandi. Endi kino kodini yuboring.")
    else:
        await callback.answer("Siz hali kanalga obuna bo'lmagansiz.", show_alert=True)


@dp.message(Command("admin"))
async def admin_panel_cmd(message: Message):
    if is_admin(message.from_user.id):
        await message.answer("Admin panel", reply_markup=admin_keyboard())


@dp.message(F.text == "📊 Statistika")
async def stats_handler(message: Message):
    if not is_admin(message.from_user.id):
        return

    await message.answer(
        f"<b>Statistika</b>\n\n"
        f"👤 Foydalanuvchilar: <b>{get_user_count()}</b>\n"
        f"🎬 Kinolar: <b>{get_movie_count()}</b>"
    )


@dp.message(F.text == "🎬 Kinolar ro'yxati")
async def movie_list_handler(message: Message):
    if not is_admin(message.from_user.id):
        return

    movies = get_all_movies()
    if not movies:
        await message.answer("Hozircha kinolar yo'q.")
        return

    text = "<b>Kinolar ro'yxati:</b>\n\n"
    for movie_id, code, title, created_at in movies:
        text += f"{movie_id}. {title} | kod: <code>{code}</code>\n"

    await message.answer(text)


@dp.message(F.text == "➕ Kino qo'shish")
async def add_movie_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.clear()
    await state.set_state(AddMovieState.code)
    await message.answer(
        "Kino kodini yuboring.\nMasalan: <code>101</code>",
        reply_markup=ReplyKeyboardRemove()
    )


@dp.message(AddMovieState.code)
async def add_movie_code(message: Message, state: FSMContext):
    code = message.text.strip()

    if get_movie_by_code(code):
        await message.answer("Bu kod allaqachon mavjud. Boshqa kod yuboring.")
        return

    await state.update_data(code=code)
    await state.set_state(AddMovieState.title)
    await message.answer("Kino nomini yuboring.")


@dp.message(AddMovieState.title)
async def add_movie_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AddMovieState.caption)
    await message.answer("Kino uchun izoh yuboring. Kerak bo'lmasa <code>-</code> yuboring.")


@dp.message(AddMovieState.caption)
async def add_movie_caption(message: Message, state: FSMContext):
    caption = message.text.strip()
    if caption == "-":
        caption = ""

    await state.update_data(caption=caption)
    await state.set_state(AddMovieState.video)
    await message.answer("Endi video yuboring.")


@dp.message(AddMovieState.video, F.video)
async def add_movie_video(message: Message, state: FSMContext):
    data = await state.get_data()
    file_id = message.video.file_id

    try:
        create_movie(
            code=data["code"],
            title=data["title"],
            caption=data["caption"],
            file_id=file_id
        )
        await state.clear()
        await message.answer("Kino muvaffaqiyatli qo'shildi.", reply_markup=admin_keyboard())
    except sqlite3.IntegrityError:
        await message.answer("Bu kod band. Boshqa kod kiriting.")


@dp.message(AddMovieState.video)
async def add_movie_video_invalid(message: Message):
    await message.answer("Iltimos, video yuboring.")


@dp.message(F.text == "✏️ Kino tahrirlash")
async def edit_movie_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    await state.clear()
    await state.set_state(EditMovieSelectState.code)
    await message.answer(
        "Tahrirlash uchun kino kodini yuboring.",
        reply_markup=ReplyKeyboardRemove()
    )


@dp.message(EditMovieSelectState.code)
async def edit_movie_select(message: Message, state: FSMContext):
    movie = get_movie_by_code(message.text.strip())

    if not movie:
        await message.answer("Bu kod bo'yicha kino topilmadi.")
        return

    movie_id, code, title, caption, file_id, created_at, updated_at = movie
    await state.clear()

    await message.answer(
        f"<b>{title}</b>\n"
        f"Kod: <code>{code}</code>\n"
        f"Izoh: {caption if caption else '-'}</b>",
        reply_markup=admin_keyboard()
    )
    await message.answer("Tanlang:", reply_markup=movie_actions_keyboard(movie_id))


@dp.callback_query(F.data.startswith("edit_title:"))
async def edit_title_callback(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    movie_id = int(callback.data.split(":")[1])
    await state.set_state(EditMovieState.title)
    await state.update_data(movie_id=movie_id)
    await callback.message.answer("Yangi kino nomini yuboring.")
    await callback.answer()


@dp.message(EditMovieState.title)
async def process_edit_title(message: Message, state: FSMContext):
    data = await state.get_data()
    update_movie_title(data["movie_id"], message.text.strip())
    await state.clear()
    await message.answer("Kino nomi yangilandi.", reply_markup=admin_keyboard())


@dp.callback_query(F.data.startswith("edit_code:"))
async def edit_code_callback(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    movie_id = int(callback.data.split(":")[1])
    await state.set_state(EditMovieState.code)
    await state.update_data(movie_id=movie_id)
    await callback.message.answer("Yangi kodni yuboring.")
    await callback.answer()


@dp.message(EditMovieState.code)
async def process_edit_code(message: Message, state: FSMContext):
    new_code = message.text.strip()
    data = await state.get_data()

    found = get_movie_by_code(new_code)
    if found and found[0] != data["movie_id"]:
        await message.answer("Bu kod boshqa kinoga biriktirilgan.")
        return

    update_movie_code(data["movie_id"], new_code)
    await state.clear()
    await message.answer("Kino kodi yangilandi.", reply_markup=admin_keyboard())


@dp.callback_query(F.data.startswith("edit_caption:"))
async def edit_caption_callback(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    movie_id = int(callback.data.split(":")[1])
    await state.set_state(EditMovieState.caption)
    await state.update_data(movie_id=movie_id)
    await callback.message.answer("Yangi izoh yuboring. Tozalash uchun - yuboring.")
    await callback.answer()


@dp.message(EditMovieState.caption)
async def process_edit_caption(message: Message, state: FSMContext):
    caption = message.text.strip()
    if caption == "-":
        caption = ""

    data = await state.get_data()
    update_movie_caption(data["movie_id"], caption)
    await state.clear()
    await message.answer("Kino izohi yangilandi.", reply_markup=admin_keyboard())


@dp.callback_query(F.data.startswith("edit_video:"))
async def edit_video_callback(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    movie_id = int(callback.data.split(":")[1])
    await state.set_state(EditMovieState.video)
    await state.update_data(movie_id=movie_id)
    await callback.message.answer("Yangi videoni yuboring.")
    await callback.answer()


@dp.message(EditMovieState.video, F.video)
async def process_edit_video(message: Message, state: FSMContext):
    data = await state.get_data()
    update_movie_file(data["movie_id"], message.video.file_id)
    await state.clear()
    await message.answer("Kino videosi yangilandi.", reply_markup=admin_keyboard())


@dp.message(EditMovieState.video)
async def process_edit_video_invalid(message: Message):
    await message.answer("Iltimos, video yuboring.")


@dp.message(F.text == "🗑 Kino o'chirish")
async def delete_movie_start(message: Message):
    if not is_admin(message.from_user.id):
        return

    movies = get_all_movies(20)
    if not movies:
        await message.answer("O'chirish uchun kino yo'q.")
        return

    builder = InlineKeyboardBuilder()
    for movie_id, code, title, _ in movies:
        builder.row(
            InlineKeyboardButton(
                text=f"🗑 {title} ({code})",
                callback_data=f"delete_movie:{movie_id}"
            )
        )
    await message.answer("O'chirish uchun kinoni tanlang:", reply_markup=builder.as_markup())


@dp.callback_query(F.data.startswith("delete_movie:"))
async def delete_movie_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    movie_id = int(callback.data.split(":")[1])
    delete_movie(movie_id)
    await callback.message.edit_text("Kino o'chirildi.")
    await callback.message.answer("Admin panel", reply_markup=admin_keyboard())
    await callback.answer()


@dp.message()
async def catch_user_code(message: Message):
    if is_admin(message.from_user.id):
        return

    if not await is_subscribed(message.from_user.id):
        await message.answer(
            "Botdan foydalanish uchun avval kanalga obuna bo'ling.",
            reply_markup=user_subscribe_keyboard()
        )
        return

    code = (message.text or "").strip()
    movie = get_movie_by_code(code)

    if not movie:
        await message.answer("Bunday kodli kino topilmadi.")
        return

    _, code, title, caption, file_id, _, _ = movie
    text = f"<b>{title}</b>\n\nKod: <code>{code}</code>"
    if caption:
        text += f"\n\n{caption}"

    await message.answer_video(video=file_id, caption=text)


async def main():
    init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
