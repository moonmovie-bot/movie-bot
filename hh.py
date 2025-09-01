import asyncio
import httpx
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = "8417568425:AAEbQ9ISjQ-teYGCVBTXbU3cpoRoPrq790Y"
API_KEY = "WDXKG2K-BBCMK9D-HDGME40-2QDPECX"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()  # НИКОГДА не передаём bot сюда

# ----- СПИСОК КАНАЛОВ -----
CHANNELS = [
    {"id": "@RezhissorPocket", "url": "https://t.me/RezhissorPocket"},
    {"id": "@moon1win", "url": "https://t.me/moon1win"}
]

# ----- ФУНКЦИЯ ПРОВЕРКИ ПОДПИСКИ -----
async def check_subscriptions(user_id: int):
    for channel in CHANNELS:
        try:
            member = await bot.get_chat_member(chat_id=channel["id"], user_id=user_id)
            if member.status in ("left", "kicked"):
                return False
        except Exception:
            return False
    return True

# ----- ПОИСК ФИЛЬМОВ -----
async def search_movies(query: str, limit=5, page=1):
    url = "https://api.kinopoisk.dev/v1.3/movie"
    params = {"name": query, "limit": limit, "page": page}
    headers = {"X-API-KEY": API_KEY}

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data.get("docs", [])
    except httpx.ReadTimeout:
        print("ReadTimeout: сервер не отвечает")
        return []
    except Exception as e:
        print("Ошибка при запросе:", e)
        return []

# ----- КНОПКИ ФИЛЬМОВ -----
def build_movies_keyboard(movies, query, page):
    buttons = []
    for i in range(0, min(len(movies), 4), 2):
        row = []
        row.append(InlineKeyboardButton(text=movies[i].get("name", "Без названия"),
                                        callback_data=f"movie_{movies[i]['id']}"))
        if i+1 < len(movies):
            row.append(InlineKeyboardButton(text=movies[i+1].get("name", "Без названия"),
                                            callback_data=f"movie_{movies[i+1]['id']}"))
        buttons.append(row)

    if len(movies) >= 5:
        buttons.append([
            InlineKeyboardButton(text=movies[4].get("name", "Без названия"),
                                 callback_data=f"movie_{movies[4]['id']}"),
            InlineKeyboardButton(text="Ещё фильмы ▶", callback_data=f"more_{query}_{page+1}")
        ])
    else:
        buttons.append([InlineKeyboardButton(text="Ещё фильмы ▶", callback_data=f"more_{query}_{page+1}")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)

# ----- ОБРАБОТКА /start -----
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    if not await check_subscriptions(message.from_user.id):
        buttons = [
            [InlineKeyboardButton(text="Подпишись 🔔", url=CHANNELS[0]['url'])],
            [InlineKeyboardButton(text="Подпишись 🔔", url=CHANNELS[1]['url'])],
            [InlineKeyboardButton(text="Проверить подписку ✅", callback_data="check_subs")]
        ]
        kb = InlineKeyboardMarkup(inline_keyboard=buttons)
        await message.answer(
            "Для использования бота необходимо подписаться на все каналы:",
            reply_markup=kb
        )
        return
    await message.answer("Привет! Напиши название фильма, и я покажу подходящие варианты.")

# ----- CALLBACK проверки подписки -----
@dp.callback_query(lambda c: c.data == "check_subs")
async def check_subs_callback(call: types.CallbackQuery):
    if await check_subscriptions(call.from_user.id):
        await call.message.answer("Спасибо! Все подписки оформлены ✅")
    else:
        await call.message.answer("Вы ещё не подписаны на все каналы 😢")
    await call.answer()

# ----- ОБРАБОТКА ТЕКСТА -----
@dp.message(lambda message: True)
async def handle_search(message: types.Message):
    if not await check_subscriptions(message.from_user.id):
        await message.answer("Сначала подпишись на все каналы, чтобы пользоваться ботом.")
        return

    query = message.text.strip()
    movies = await search_movies(query)
    if not movies:
        await message.answer("Фильмы не найдены 😢")
        return

    keyboard = build_movies_keyboard(movies, query, page=1)
    await message.answer("Вот что я нашёл:", reply_markup=keyboard)

# ----- CALLBACK для фильмов и "Ещё фильмы" -----
@dp.callback_query()
async def callback_handler(call: types.CallbackQuery):
    data = call.data
    if data.startswith("movie_"):
        movie_id = data.split("_")[1]
        await show_movie(call.message.chat.id, movie_id)
    elif data.startswith("more_"):
        _, query, page = data.split("_")
        page = int(page)
        movies = await search_movies(query, page=page)
        if not movies:
            await call.message.answer("Больше фильмов не найдено 😢")
            return
        keyboard = build_movies_keyboard(movies, query, page)
        await call.message.answer("Ещё фильмы:", reply_markup=keyboard)
    await call.answer()

# ----- ПОКАЗ ФИЛЬМА -----
async def show_movie(chat_id, movie_id):
    url = f"https://api.kinopoisk.dev/v1.3/movie/{movie_id}"
    headers = {"X-API-KEY": API_KEY}

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            movie = resp.json()
    except Exception as e:
        await bot.send_message(chat_id, f"Ошибка при получении фильма: {e}")
        return

    name = movie.get("name", "Без названия")
    year = movie.get("year", "—")
    rating = movie.get("rating", {}).get("kp", "—")
    description = movie.get("description") or "Описание отсутствует"
    poster = movie.get("poster", {}).get("url")
    trailers = movie.get("videos", {}).get("trailers", [])

    text = f"{name} ({year})\nРейтинг: {rating}\n\n{description}"
    MAX_CAPTION_LENGTH = 1024
    if len(text) > MAX_CAPTION_LENGTH:
        text = text[:MAX_CAPTION_LENGTH - 3] + "..."

    buttons = None
    if trailers:
        trailer_url = trailers[0].get("url")
        if trailer_url:
            kb = InlineKeyboardBuilder()
            kb.button(text="Смотреть трейлер ▶", url=trailer_url)
            buttons = kb.as_markup()

    try:
        if poster:
            await bot.send_photo(chat_id=chat_id, photo=poster, caption=text, reply_markup=buttons)
        else:
            await bot.send_message(chat_id, text, reply_markup=buttons)
    except Exception:
        await bot.send_message(chat_id, "Не удалось найти информацию о фильме 😢")

# ----- ЗАПУСК БОТА -----
if __name__ == "__main__":
    async def main():
        # отключаем вебхук, чтобы polling заработал
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)

    asyncio.run(main())

























