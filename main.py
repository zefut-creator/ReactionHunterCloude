import asyncio, logging, os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from bot.db import Database
from bot.handlers import register

load_dotenv()
async def main():
    token=os.getenv("BOT_TOKEN")
    if not token: raise RuntimeError("BOT_TOKEN не задан в переменных окружения")
    logging.basicConfig(level=logging.INFO)
    db=Database(os.getenv("DATABASE_PATH","data/bot.sqlite3"))
    await db.init()
    bot=Bot(token,default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp=Dispatcher()
    register(dp,db)
    await dp.start_polling(bot)
if __name__=="__main__": asyncio.run(main())
