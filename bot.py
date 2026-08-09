import asyncio
import os
import pyotp
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, CopyTextButton
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# রেন্ডারের এনভায়রনমেন্ট ভেরিয়েবল থেকে টোকেন নেওয়া হবে
TOKEN = os.environ.get("TOKEN")

active_tasks = {}
all_users = set()
user_secrets = {}

def mask_secret(secret: str) -> str:
    """Masks secret key for privacy: JBSWY3DPEHPK3PXP -> JB************XP"""
    if len(secret) <= 4:
        return "*" * len(secret)
    return secret[:2] + "*" * (len(secret) - 4) + secret[-2:]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    all_users.add(user_id)
    
    msg = (
        "🛡️ **CYBER-SECURE 2FA VAULT** 🛡️\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "⚡ *Status:* Online & Ready\n\n"
        "📥 Send your secret key, and I will generate your live OTP.\n\n"
        "👇 Tap the button to stop the active session anytime."
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total_unique_users = len(all_users)
    current_active_sessions = len(active_tasks)
    
    stats_msg = (
        "📊 **BOT STATISTICS** 📊\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 **Total Unique Users:** `{total_unique_users}`\n"
        f"⚡ **Active Sessions Now:** `{current_active_sessions}`"
    )
    await update.message.reply_text(stats_msg, parse_mode="Markdown")

async def stop_button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Session Stopped 🛑")
    
    user_id = query.from_user.id
    if user_id in active_tasks:
        active_tasks[user_id].cancel()
        del active_tasks[user_id]
    if user_id in user_secrets:
        del user_secrets[user_id]
    
    try:
        await query.message.delete()
    except Exception:
        pass

async def refresh_button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    if user_id not in user_secrets:
        await query.answer("Session expired. Please send your secret key again.", show_alert=True)
        return

    secret = user_secrets[user_id]
    totp = pyotp.TOTP(secret)
    otp = totp.now()
    masked_key = mask_secret(secret)

    keyboard = [
        [
            InlineKeyboardButton("📋 Copy", copy_text=CopyTextButton(text=str(otp))),
            InlineKeyboardButton("🔄 Refresh", callback_data="refresh_2fa")
        ],
        [InlineKeyboardButton("🛑 Stop", callback_data="stop_2fa")]
    ]

    try:
        await query.message.edit_text(
            f"🔐 **LIVE 2FA TOKEN GENERATOR**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🔑 **PASSCODE:**\n"
            f"`{otp}`\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🛡️ **Secret Key:**\n"
            f"`{masked_key}`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        await query.answer("Passcode Refreshed! 🔄")
    except Exception:
        await query.answer("Passcode is already up to date!")

async def auto_update_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    all_users.add(user_id)
    
    try:
        await update.message.delete()
    except Exception:
        pass
    
    if user_id in active_tasks:
        active_tasks[user_id].cancel()

    secret = update.message.text.strip().replace(" ", "").upper()
    user_secrets[user_id] = secret
    masked_key = mask_secret(secret)

    try:
        totp = pyotp.TOTP(secret)
        otp = totp.now()
        
        keyboard = [
            [
                InlineKeyboardButton("📋 Copy", copy_text=CopyTextButton(text=str(otp))),
                InlineKeyboardButton("🔄 Refresh", callback_data="refresh_2fa")
            ],
            [InlineKeyboardButton("🛑 Stop", callback_data="stop_2fa")]
        ]
        
        sent_msg = await update.message.reply_text(
            f"🔐 **LIVE 2FA TOKEN GENERATOR**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🔑 **PASSCODE:**\n"
            f"`{otp}`\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🛡️ **Secret Key:**\n"
            f"`{masked_key}`",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        async def run_loop():
            try:
                await asyncio.sleep(600)
                await sent_msg.delete()
                if user_id in active_tasks:
                    del active_tasks[user_id]
                if user_id in user_secrets:
                    del user_secrets[user_id]
            except Exception:
                pass

        task = asyncio.create_task(run_loop())
        active_tasks[user_id] = task

    except Exception:
        await update.message.reply_text("❌ **Access Denied:** Invalid Base32 secret key format. Please check and try again.")

def main():
    app = (
        Application.builder()
        .token(TOKEN)
        .read_timeout(30)
        .write_timeout(30)
        .connect_timeout(30)
        .pool_timeout(30)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CallbackQueryHandler(stop_button_handler, pattern="stop_2fa"))
    app.add_handler(CallbackQueryHandler(refresh_button_handler, pattern="refresh_2fa"))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, auto_update_otp))
    
    print("Bot is running...")
    app.run_polling(timeout=30, drop_pending_updates=True)

if __name__ == "__main__":
    main()