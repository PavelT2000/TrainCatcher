import asyncio
import logging
import os
import re
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message
from tasks import monitor_train_task
import aiohttp

load_dotenv()
API_TOKEN = os.getenv('BOT_TOKEN')

if not API_TOKEN:
    exit("Error: BOT_TOKEN not found")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# Хранилище активных задач: {(chat_id, train_id): asyncio.Task}
active_tasks = {}

def validate_train_number(train_id: str) -> bool:
    # Валидация: номер поезда обычно цифры + буквы (напр. 859Б, 001А)
    return bool(re.match(r'^\d{3}[А-ЯA-Z]?$', train_id))

@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "🚂 **БЖД Монитор**\n\n"
        "➕ **Добавить:** `[ссылка] [номер_поезда]`\n"
        "➖ **Удалить:** `/stop [номер_поезда]`\n"
        "📋 **Список:** `/list`",
        parse_mode="Markdown"
    )

@dp.message(Command("list"))
async def cmd_list(message: Message):
    chat_id = message.chat.id
    trains = [tid for (cid, tid) in active_tasks.keys() if cid == chat_id]
    
    if not trains:
        return await message.answer("У вас нет активных мониторингов.")
    
    await message.answer("🔎 Вы следите за поездами:\n" + "\n".join([f"• `{t}`" for t in trains]), parse_mode="Markdown")

@dp.message(Command("stop"))
async def cmd_stop(message: Message):
    parts = message.text.split()
    if len(parts) < 2:
        return await message.answer("Укажите номер поезда: `/stop 859Б`", parse_mode="Markdown")
    
    train_id = parts[1].upper()
    key = (message.chat.id, train_id)
    
    if key in active_tasks:
        active_tasks[key].cancel() # Останавливаем цикл в tasks.py
        del active_tasks[key]
        await message.answer(f"🛑 Мониторинг поезда `{train_id}` остановлен.", parse_mode="Markdown")
    else:
        await message.answer(f"Задач по поезду `{train_id}` не найдено.")

@dp.message(F.text.contains("http"))
async def handle_monitor(message: Message):
    parts = message.text.split()
    if len(parts) < 2:
        return await message.answer("❌ Формат: `[ссылка] [номер_поезда]`")
    
    url, train_id = parts[0], parts[1].upper()
    chat_id = message.chat.id

    if not validate_train_number(train_id):
        return await message.answer(f"❓ `{train_id}` — некорректный формат номера.")

    if (chat_id, train_id) in active_tasks:
        return await message.answer(f"⚠ Вы уже следите за поездом `{train_id}`.")

    # --- НОВАЯ ВАЛИДАЦИЯ НАЛИЧИЯ ПОЕЗДА НА САЙТЕ ---
    await message.answer("⏳ Проверяю наличие поезда по ссылке...")
    
    async with aiohttp.ClientSession() as session:
        try:
            from parser import check_train_availability
            check = await check_train_availability(session, url, train_id)
            
            if check.get("status") == "error":
                return await message.answer(f"❌ Ошибка: {check.get('message')}. Проверьте номер поезда и ссылку.")
            
            # Если билеты УЖЕ есть, сразу сообщаем и не запускаем мониторинг
            if check.get("available"):
                details = "\n".join([f"• {d}" for d in check['details']])
                return await message.answer(f"✅ Билеты уже в наличии!\n\n{details}\n\n🔗 {url}")

        except PermissionError:
            return await message.answer("❌ Сайт заблокировал проверочный запрос. Попробуйте позже.")
        except Exception as e:
            return await message.answer(f"❌ Не удалось проверить ссылку: {e}")

    # --- ЕСЛИ ВСЕ ОК, ЗАПУСКАЕМ ---
    task = asyncio.create_task(monitor_train_task(bot, chat_id, url, train_id, active_tasks))
    active_tasks[(chat_id, train_id)] = task
    
    await message.answer(f"🎯 Поезд найден! Задача принята. Напишу, как только появятся места.")
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())