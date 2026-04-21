import asyncio
import re
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.types import BufferedInputFile
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

import config
import ai_service

# Setup logging
logging.basicConfig(level=logging.INFO)

# Check if token is set
if not config.TELEGRAM_TOKEN or config.TELEGRAM_TOKEN == "вставьте_ваш_токен_здесь":
    print("WARNING: TELEGRAM_TOKEN is not set in .env! Please update the file.")
    exit(1)

# Initialize bot and dispatcher
bot = Bot(token=config.TELEGRAM_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# Memory storage for user conversations: user_id -> list of messages
user_sessions = {}

@dp.message(CommandStart())
async def command_start_handler(message: types.Message) -> None:
    # Reset conversation for this user
    user_sessions[message.from_user.id] = []
    
    welcome_text = (
        f"Привет, {message.from_user.full_name}! 👋\n\n"
        "Я — <b>AisMebel Pro</b>, твой персональный эксперт по мебели.\n"
        "Я помогу тебе спроектировать мебель, сделаю визуализацию и рассчитаю стоимость материалов.\n\n"
        "Для начала расскажи: что будем делать (кухня, шкаф, кровать) и какие есть примерные размеры?"
    )
    await message.answer(welcome_text)

@dp.message()
async def message_handler(message: types.Message) -> None:
    user_id = message.from_user.id
    
    # Initialize history if not present
    if user_id not in user_sessions:
        user_sessions[user_id] = []
        
    history = user_sessions[user_id]
    
    # Add user message to history
    history.append({"role": "user", "content": message.text})
    
    # Send a temporary waiting message
    status_msg = await message.answer("🔄 Изучаю вводные, делаю расчеты...")
    
    # Ask GPT
    bot_reply = await ai_service.ask_gpt(history)
    
    # Append the raw reply to the history so the context is preserved
    history.append({"role": "assistant", "content": bot_reply})
    
    # Keep history manageable (last 20 messages)
    if len(history) > 20:
        user_sessions[user_id] = history[-20:]

    # Check if GPT included an English prompt for image generation
    prompt_match = re.search(r'\[PROMPT\](.*?)\[/PROMPT\]', bot_reply, re.IGNORECASE | re.DOTALL)
    
    image_bytes = None
    
    if prompt_match:
        # We found a tag to generate an image
        english_prompt = prompt_match.group(1).strip()
        
        # Remove the system prompt tags from the text we show to the user
        bot_reply_clean = re.sub(r'\[PROMPT\].*?\[/PROMPT\]', '', bot_reply, flags=re.IGNORECASE | re.DOTALL).strip()
        
        await bot.edit_message_text(
            "🎨 Подготавливаю визуализацию для проекта. Подождите пару секунд...", 
            chat_id=message.chat.id, 
            message_id=status_msg.message_id
        )
        
        # Call Gemini in a separate thread so we don't block the async event loop
        image_bytes = await asyncio.to_thread(ai_service.generate_image_gemini, english_prompt)
        
        bot_reply_to_send = bot_reply_clean if bot_reply_clean else "Визуал для вашего проекта готов!"
    else:
        bot_reply_to_send = bot_reply

    # Delete the "waiting" status message
    await bot.delete_message(chat_id=message.chat.id, message_id=status_msg.message_id)

    # Send the final response to the user
    try:
        # We set parse_mode=None to avoid Markdown parsing errors from raw GPT text
        if image_bytes:
            photo = BufferedInputFile(image_bytes, filename="design.jpg")
            # If caption is too long, telegram limits caption to 1024 chars. 
            if len(bot_reply_to_send) > 1000:
                # If too long, send photo first, then text separately
                await message.answer_photo(photo=photo)
                await message.answer(bot_reply_to_send, parse_mode=None)
            else:
                await message.answer_photo(photo=photo, caption=bot_reply_to_send, parse_mode=None)
        else:
            await message.answer(bot_reply_to_send, parse_mode=None)
    except Exception as e:
        print(f"Error sending message: {e}")
        await message.answer("Произошла ошибка при отправке ответа.")

async def main() -> None:
    print("AisMebel Pro бот запускается...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
