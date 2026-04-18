import asyncio
import logging
import aiohttp
import os
from parser import check_train_availability

CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL', 10))

async def monitor_train_task(bot, chat_id, url, train_id, tasks_dict):
    async with aiohttp.ClientSession() as session:
        try:
            while True:
                result = await check_train_availability(session, url, train_id)
                
                if result.get("available"):
                    details = "\n".join([f"• {d}" for d in result['details']])
                    await bot.send_message(
                        chat_id, 
                        f"🚨 **БИЛЕТЫ ЕСТЬ!**\nПоезд: `{train_id}`\n\n{details}\n\n🔗 {url}",
                        parse_mode="Markdown"
                    )
                    break # Выход из цикла завершит задачу

                await asyncio.sleep(CHECK_INTERVAL)

        except PermissionError:
            await bot.send_message(chat_id, f"❌ Бан поезда `{train_id}`: сайт ограничил доступ.")
        except asyncio.CancelledError:
            logging.info(f"Task for {train_id} was cancelled by user.")
            raise # Важно пробросить, чтобы asyncio знал, что задача отменена
        except Exception as e:
            logging.error(f"Error in task {train_id}: {e}")
        finally:
            # Удаляем себя из списка активных задач в любом случае при завершении
            tasks_dict.pop((chat_id, train_id), None)