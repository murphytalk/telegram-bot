import random
import pandas as pd

from telegram import Update
from telegram.ext import ContextTypes

# Command registry: (command_name, description, handler_function)
# This list is used by /help to display available commands
COMMANDS = []


def register_command(name: str, description: str):
    """Decorator to register a command handler."""
    def decorator(func):
        COMMANDS.append((name, description, func))
        return func
    return decorator


@register_command("help", "Show available commands")
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show help message with all available commands."""
    if not COMMANDS:
        await update.message.reply_text("No commands available.")
        return

    help_text = "*Available commands:*\n\n"
    for name, description, _ in COMMANDS:
        help_text += f"• /{name} — {description}\n"

    await update.message.reply_text(help_text, parse_mode="MarkdownV2")


@register_command("status", "Show bot status")
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show bot status information."""
    from main import bot_status, start_time, recent_messages
    from datetime import datetime

    uptime_seconds = (datetime.now() - start_time).total_seconds()
    uptime_str = f"{int(uptime_seconds // 3600)}h {int((uptime_seconds % 3600) // 60)}m"

    # Emoji and color based on status
    if bot_status == "running":
        status_emoji = "🟢"
    else:
        status_emoji = "🔴"

    status_text = (
        f"{status_emoji} *Bot Status:* `{bot_status}`\n"
        f"⏱️ *Uptime:* `{uptime_str}`\n"
        f"📬 *Messages received:* `{len(recent_messages)}`"
    )

    await update.message.reply_text(status_text, parse_mode="MarkdownV2")


@register_command("messages", "Show recent messages")
async def messages_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show recent messages received by the bot."""
    from main import recent_messages

    if not recent_messages:
        await update.message.reply_text("No messages received yet.")
        return

    text = "*Recent messages:*\n\n"
    for msg in recent_messages[:10]:
        text += f"• @{msg['username']}: {msg['text']}\n"

    await update.message.reply_text(text, parse_mode="MarkdownV2")


@register_command("sample", "Post a sample message with random data")
async def sample_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Post a sample message with random data table to the group/topic."""
    from main import send_msg

    # Get chat_id from where the command was sent
    chat_id = str(update.effective_chat.id)

    # Get message_thread_id if in a group topic
    message_thread_id = None
    if update.message and update.message.message_thread_id:
        message_thread_id = update.message.message_thread_id

    # Generate random DataFrame
    df = pd.DataFrame({
        "Name": [random.choice(["Alice", "Bob", "Charlie", "Diana", "Eve"]) for _ in range(5)],
        "Age": [random.randint(20, 50) for _ in range(5)],
        "Score": [random.randint(60, 100) for _ in range(5)],
        "Department": [random.choice(["IT", "HR", "Sales", "Marketing", "Finance"]) for _ in range(5)],
    })

    # Send message with sample text and hashtag, followed by the DataFrame
    # Note: # is escaped in MarkdownV2 to prevent heading formatting
    await send_msg(
        chat_id=chat_id,
        message="This is a sample message \\#test",
        message_thread_id=message_thread_id,
        df=df,
    )
