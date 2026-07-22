import logging
import json
import os

os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)
os.environ.pop("http_proxy", None)
os.environ.pop("https_proxy", None)

from telegram import Update, Message
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Config ---
BOT_TOKEN = "bot token"
CONTROL_CHAT_ID = 2125428469
TARGET_CHAT_ID = 691790862
SAVE_FILE = "sent_messages.json"
START_FILE = "start_message.json"
USERS_FILE = "known_users.json"

# --- State ---
bot_sent_message_ids = []
relay_mode_enabled = False
start_message = ""
known_users = []

# --- JSON persistence ---
def save_message_ids():
    try:
        with open(SAVE_FILE, "w") as f:
            json.dump(bot_sent_message_ids, f)
    except Exception as e:
        logger.error(f"Error saving message IDs: {e}")

def load_message_ids():
    global bot_sent_message_ids
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r") as f:
                bot_sent_message_ids = json.load(f)
            logger.info(f"Loaded {len(bot_sent_message_ids)} message IDs")
        except Exception as e:
            logger.error(f"Error loading message IDs: {e}")
            bot_sent_message_ids = []
    else:
        bot_sent_message_ids = []

def save_start_message(text):
    try:
        with open(START_FILE, "w") as f:
            json.dump(text, f)
    except Exception as e:
        logger.error(f"Error saving start message: {e}")

def load_start_message():
    global start_message
    if os.path.exists(START_FILE):
        try:
            with open(START_FILE, "r") as f:
                start_message = json.load(f)
            logger.info("Loaded start message")
        except Exception as e:
            logger.error(f"Error loading start message: {e}")
            start_message = "Welcome!"
    else:
        start_message = "Welcome!"

def save_known_users():
    try:
        with open(USERS_FILE, "w") as f:
            json.dump(known_users, f)
    except Exception as e:
        logger.error(f"Error saving known users: {e}")

def load_known_users():
    global known_users
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r") as f:
                known_users = json.load(f)
            logger.info(f"Loaded {len(known_users)} known users")
        except Exception as e:
            logger.error(f"Error loading known users: {e}")
            known_users = []
    else:
        known_users = []

# --- /sendtarget command ---
async def sendtarget_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.id != CONTROL_CHAT_ID:
        return
    message = update.message
    if not message or not message.text:
        await context.bot.send_message(CONTROL_CHAT_ID, "Usage: /sendtarget <message>")
        return
    text = message.text.partition(" ")[2]
    if not text.strip():
        await context.bot.send_message(CONTROL_CHAT_ID, "Usage: /sendtarget <message>")
        return
    try:
        sent_msg = await context.bot.send_message(TARGET_CHAT_ID, text=text)
        bot_sent_message_ids.append((TARGET_CHAT_ID, sent_msg.message_id))
        save_message_ids()
        await context.bot.send_message(CONTROL_CHAT_ID, "✅ Message sent to target and tracked.")
    except Exception as e:
        logger.error(f"Error sending: {e}")
        await context.bot.send_message(CONTROL_CHAT_ID, "❌ Failed to send message.")

# --- /send command (broadcast) ---
async def send_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.id != CONTROL_CHAT_ID:
        return
    message = update.message
    if not message or not message.text:
        await context.bot.send_message(CONTROL_CHAT_ID, "Usage: /send <message>")
        return
    text = message.text.partition(" ")[2]
    if not text.strip():
        await context.bot.send_message(CONTROL_CHAT_ID, "Usage: /send <message>")
        return
    if not known_users:
        await context.bot.send_message(CONTROL_CHAT_ID, "⚠️ No known users to broadcast to.")
        return
    sent_count = 0
    failed_count = 0
    for uid in known_users:
        try:
            sent_msg = await context.bot.send_message(chat_id=uid, text=text)
            bot_sent_message_ids.append((uid, sent_msg.message_id))
            sent_count += 1
        except Exception as e:
            logger.error(f"Failed to send to {uid}: {e}")
            failed_count += 1
    save_message_ids()
    await context.bot.send_message(CONTROL_CHAT_ID, f"✅ Sent to {sent_count} users. Failed: {failed_count}")

# --- /delete command ---
async def delete_bot_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.id != CONTROL_CHAT_ID:
        return
    if not bot_sent_message_ids:
        await context.bot.send_message(CONTROL_CHAT_ID, "⚠️ No messages to delete.")
        return
    deleted = 0
    failed = 0
    for chat_id, msg_id in bot_sent_message_ids:
        try:
            await context.bot.delete_message(chat_id, msg_id)
            deleted += 1
        except Exception as e:
            logger.error(f"Failed to delete message {msg_id} in chat {chat_id}: {e}")
            failed += 1
    bot_sent_message_ids.clear()
    save_message_ids()
    await context.bot.send_message(CONTROL_CHAT_ID, f"🗑️ Deleted {deleted}. Failed: {failed}")

# --- /startrelay ---
async def start_relay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global relay_mode_enabled
    if update.effective_chat.id != CONTROL_CHAT_ID:
        return
    relay_mode_enabled = True
    await context.bot.send_message(CONTROL_CHAT_ID, "🔄 Relay mode enabled.")

# --- /endrelay ---
async def end_relay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global relay_mode_enabled
    if update.effective_chat.id != CONTROL_CHAT_ID:
        return
    relay_mode_enabled = False
    await context.bot.send_message(CONTROL_CHAT_ID, "⛔ Relay mode disabled.")

# --- /setstart ---
async def set_start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global start_message
    if update.effective_chat.id != CONTROL_CHAT_ID:
        return
    message = update.message
    if not message or not message.text:
        await context.bot.send_message(CONTROL_CHAT_ID, "Usage: /setstart <message>")
        return
    text = message.text.partition(" ")[2]
    if not text.strip():
        await context.bot.send_message(CONTROL_CHAT_ID, "Usage: /setstart <message>")
        return
    start_message = text
    save_start_message(text)
    await context.bot.send_message(CONTROL_CHAT_ID, "✅ Start message updated.")

# --- /start handler ---
async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.id == CONTROL_CHAT_ID:
        return
    chat_id = update.effective_chat.id
    if chat_id not in known_users:
        known_users.append(chat_id)
        save_known_users()
        logger.info(f"New user tracked via /start: {chat_id}")
    await context.bot.forward_message(
        chat_id=CONTROL_CHAT_ID,
        from_chat_id=chat_id,
        message_id=update.message.message_id
    )
    await update.message.reply_text(start_message)

# --- Relay control to target ---
async def relay_control_to_target(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.id != CONTROL_CHAT_ID or not relay_mode_enabled:
        return
    message: Message = update.message
    if not message or (message.text and message.text.startswith("/")):
        return
    try:
        if message.voice:
            sent = await context.bot.send_voice(TARGET_CHAT_ID, message.voice.file_id)
        elif message.audio:
            sent = await context.bot.send_audio(TARGET_CHAT_ID, message.audio.file_id)
        elif message.photo:
            sent = await context.bot.send_photo(TARGET_CHAT_ID, message.photo[-1].file_id)
        elif message.document:
            sent = await context.bot.send_document(TARGET_CHAT_ID, message.document.file_id)
        elif message.video:
            sent = await context.bot.send_video(TARGET_CHAT_ID, message.video.file_id)
        elif message.sticker:
            sent = await context.bot.send_sticker(TARGET_CHAT_ID, message.sticker.file_id)
        elif message.text:
            sent = await context.bot.send_message(TARGET_CHAT_ID, message.text)
        else:
            await context.bot.send_message(CONTROL_CHAT_ID, "⚠️ Unsupported message type.")
            return
        bot_sent_message_ids.append((TARGET_CHAT_ID, sent.message_id))
        save_message_ids()
        await context.bot.send_message(CONTROL_CHAT_ID, "Sent ✅")
    except Exception as e:
        logger.error(f"Failed to relay message: {e}")
        await context.bot.send_message(CONTROL_CHAT_ID, "❌ Failed to send.")

# --- Forward and delete from non-control users ---
async def forward_and_clean(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.id == CONTROL_CHAT_ID:
        return
    message: Message = update.message
    if not message:
        return
    chat_id = update.effective_chat.id
    if chat_id not in known_users:
        known_users.append(chat_id)
        save_known_users()
        logger.info(f"New user tracked: {chat_id}")
    try:
        await context.bot.forward_message(
            chat_id=CONTROL_CHAT_ID,
            from_chat_id=chat_id,
            message_id=message.message_id
        )
        await context.bot.delete_message(chat_id=chat_id, message_id=message.message_id)
    except Exception as e:
        logger.error(f"Forward/delete failed: {e}")

# --- Main ---
def main():
    load_message_ids()
    load_start_message()
    load_known_users()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("sendtarget", sendtarget_command, filters.Chat(chat_id=CONTROL_CHAT_ID)))
    app.add_handler(CommandHandler("send", send_command, filters.Chat(chat_id=CONTROL_CHAT_ID)))
    app.add_handler(CommandHandler("delete", delete_bot_messages, filters.Chat(chat_id=CONTROL_CHAT_ID)))
    app.add_handler(CommandHandler("startrelay", start_relay, filters.Chat(chat_id=CONTROL_CHAT_ID)))
    app.add_handler(CommandHandler("endrelay", end_relay, filters.Chat(chat_id=CONTROL_CHAT_ID)))
    app.add_handler(CommandHandler("setstart", set_start_command, filters.Chat(chat_id=CONTROL_CHAT_ID)))
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(MessageHandler(
        filters.Chat(chat_id=CONTROL_CHAT_ID) & ~filters.COMMAND, relay_control_to_target
    ))
    app.add_handler(MessageHandler(
        ~filters.Chat(chat_id=CONTROL_CHAT_ID), forward_and_clean
    ))

    logger.info("🤖 Bot started and running (no MongoDB)...")
    app.run_polling()

if __name__ == "__main__":
    main()
