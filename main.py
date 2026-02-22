import argparse
import sys
from pathlib import Path
import asyncio
import logging
import logging.handlers
import io
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
import pandas as pd
from prettytable import PrettyTable
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import os

# Get projects directory (2 levels up from this file)
_projects_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_projects_dir))

from config import BOT_TOKEN, MY_CHAT_ID, SUPER_GROUP_ID, Topic
import commands


# Configure logging (default to console, will be updated if log_file is specified)
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Suppress httpx INFO logs (only show errors)
logging.getLogger("httpx").setLevel(logging.WARNING)


def setup_logging(log_file: str | None):
    """Configure logging with optional file output and daily rotation."""
    if log_file is None:
        return

    # Create rotating file handler - daily rotation, keep 7 days
    file_handler = logging.handlers.TimedRotatingFileHandler(
        log_file,
        when='midnight',
        interval=1,
        backupCount=7,
        encoding='utf-8',
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )

    # Remove default handler and add file handler
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    root_logger.addHandler(file_handler)
    root_logger.setLevel(logging.INFO)

    logger.info(f"Logging to file: {log_file}")

# In-memory storage
recent_messages = []
start_time = datetime.now()
bot_status = "starting"


def log_sent_message(func):
    """Decorator to automatically log sent messages."""
    async def wrapper(*args, **kwargs):
        result = await func(*args, **kwargs)
        text = kwargs.get("message", "")
        topic = kwargs.get("message_thread_id")
        if topic is not None:
            try:
                topic = Topic(topic).name
            except ValueError:
                topic = str(topic)
        chat_id = kwargs.get("chat_id", "")
        first_line = text.split('\n')[0] if text else ""
        msg_data = {
            "chat_id": chat_id,
            "username": "bot",
            "text": first_line,
            "timestamp": datetime.now().isoformat(),
            "topic": topic,
            "direction": "sent",
        }
        recent_messages.insert(0, msg_data)
        if len(recent_messages) > 50:
            recent_messages.pop()
        return result
    return wrapper

# Global application reference
app_telegram: Application | None = None


class SendMessageRequest(BaseModel):
    topic: str | None = None
    text: str
    sendToMe: bool = False


def _render_dataframe_ascii(df: pd.DataFrame) -> str:
    """Render DataFrame as ASCII table using prettytable."""
    table = PrettyTable()
    table.field_names = list(df.columns)

    # Limit rows to prevent too large output
    display_df = df.head(20)
    for _, row in display_df.iterrows():
        table.add_row([str(val) for val in row.values])

    if len(df) > 20:
        table.add_row(["..."] * len(df.columns))

    return table.get_string()


def _render_dataframe_as_image(df: pd.DataFrame) -> io.BytesIO:
    """Render DataFrame as an image using matplotlib."""
    fig, ax = plt.subplots(figsize=(max(8, len(df.columns) * 2), min(max(4, len(df) * 0.4), 12)))
    ax.axis('off')

    # Create table
    table = ax.table(
        cellText=df.values,
        colLabels=df.columns,
        cellLoc='center',
        loc='center',
        colColours=['#4a90d9'] * len(df.columns)
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.2, 1.5)

    # Style header
    for j in range(len(df.columns)):
        table[(0, j)].set_text_props(weight='bold', color='white')

    plt.tight_layout()

    # Save to buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=100, bbox_inches='tight', facecolor='#1f2937')
    plt.close(fig)
    buf.seek(0)
    return buf


@log_sent_message
async def send_msg(
    chat_id: str,
    message: str,
    message_thread_id: int | None = None,
    df: pd.DataFrame | None = None,
    dry_run: bool = False,
):
    """
    Send a message with optional DataFrame attachment.

    Args:
        chat_id: Target chat ID
        message: Message text (valid MarkdownV2)
        message_thread_id: Message thread ID (omit for MY_CHAT_ID)
        df: Optional pandas DataFrame to include
        dry_run: If True, skip actual API call (for testing)
    """
    if dry_run:
        return

    if os.environ.get("TESTING"):
        return  # Skip actual API call in test mode

    if not app_telegram:
        raise RuntimeError("Bot not initialized")

    # Send message without DataFrame
    if df is None:
        await app_telegram.bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode="MarkdownV2",
            message_thread_id=message_thread_id if chat_id != MY_CHAT_ID else None,
        )
        return

    # Render DataFrame as ASCII table
    ascii_table = _render_dataframe_ascii(df)

    # Send message with ASCII table
    full_message = f"{message}\n\n```\n{ascii_table}\n```"
    await app_telegram.bot.send_message(
        chat_id=chat_id,
        text=full_message,
        parse_mode="MarkdownV2",
        message_thread_id=message_thread_id if chat_id != MY_CHAT_ID else None,
    )

    # Send DataFrame as image
    image_buf = _render_dataframe_as_image(df)
    await app_telegram.bot.send_photo(
        chat_id=chat_id,
        photo=image_buf,
        message_thread_id=message_thread_id if chat_id != MY_CHAT_ID else None,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global app_telegram, bot_status

    # Initialize and start Telegram bot
    app_telegram = Application.builder().token(BOT_TOKEN).build()

    # Add handlers - register all commands from commands.py
    for name, _, handler in commands.COMMANDS:
        app_telegram.add_handler(CommandHandler(name, handler))

    app_telegram.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    # Start polling in background
    await app_telegram.initialize()
    await app_telegram.start()
    if app_telegram.updater:
        asyncio.create_task(app_telegram.updater.start_polling())

    bot_status = "running"
    logger.info("Telegram bot started with long polling")

    yield

    # Shutdown
    if app_telegram:
        await app_telegram.stop()
        bot_status = "stopped"
        logger.info("Telegram bot stopped")


app = FastAPI(lifespan=lifespan)
templates = Jinja2Templates(directory="templates")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message:
        await update.message.reply_text(
            "Hello! I'm your bot. Send me a message and I'll echo it back."
        )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.effective_chat:
        msg_data = {
            "chat_id": update.effective_chat.id,
            "username": update.effective_chat.username or "Unknown",
            "text": update.message.text,
            "timestamp": datetime.now().isoformat(),
        }
        recent_messages.insert(0, msg_data)
        if len(recent_messages) > 50:
            recent_messages.pop()

        await update.message.reply_text(f"You said: {update.message.text}")


# API Routes
@app.get("/health")
async def health_check():
    polling_status = "unknown"
    if app_telegram and app_telegram.updater:
        try:
            polling_status = "running" if app_telegram.updater.running else "stopped"
        except Exception:
            polling_status = "error"

    return {
        "status": "ok",
        "bot_status": bot_status,
        "polling_status": polling_status,
        "uptime_seconds": (datetime.now() - start_time).total_seconds(),
        "start_time": start_time.isoformat(),
    }


@app.post("/send")
async def send_message(req: SendMessageRequest):
    if not app_telegram:
        raise HTTPException(status_code=500, detail="Bot not initialized")

    try:
        if req.sendToMe:
            chat_id = MY_CHAT_ID
            message_thread_id = None
            topic_name = None
        else:
            if not req.topic:
                raise HTTPException(status_code=400, detail="topic is required when sending to group")
            chat_id = SUPER_GROUP_ID
            topic_enum = Topic[req.topic]
            message_thread_id = topic_enum.value
            topic_name = req.topic

        await send_msg(chat_id=chat_id, message=req.text, message_thread_id=message_thread_id)
        return {"success": True, "topic": topic_name, "message_thread_id": message_thread_id}
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Invalid topic: {req.topic}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# Dashboard Routes
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    topics = [(t.name, t.value) for t in Topic]
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "bot_status": bot_status,
            "uptime_seconds": int((datetime.now() - start_time).total_seconds()),
            "start_time": start_time.strftime("%Y-%m-%d %H:%M:%S"),
            "message_count": len(recent_messages),
            "recent_messages": recent_messages[:10],
            "my_chat_id": MY_CHAT_ID,
            "super_group_id": SUPER_GROUP_ID,
            "topics": topics,
            "selected_recipient": "group",
            "selected_topic": Topic.DailyFinReport.value,
        },
    )


@app.post("/dashboard/send", response_class=HTMLResponse)
async def dashboard_send(
    request: Request,
    recipient: str = Form(...),
    topic: str = Form(None),
    text: str = Form(...),
):
    # Determine chat_id based on recipient
    if recipient == "group":
        chat_id = SUPER_GROUP_ID
    else:
        chat_id = MY_CHAT_ID

    if not app_telegram:
        return HTMLResponse(
            "<div class='text-red-500'>Bot not initialized</div>", status_code=500
        )

    try:
        message_thread_id = int(topic) if recipient == "group" and topic else None
        await send_msg(chat_id=chat_id, message=text, message_thread_id=message_thread_id)
        success = True
        error_msg = None
    except Exception as e:
        success = False
        error_msg = str(e)

    topics = [(t.name, t.value) for t in Topic]

    return templates.TemplateResponse(
        "partials/message_form.html",
        {
            "request": request,
            "bot_status": bot_status,
            "uptime_seconds": int((datetime.now() - start_time).total_seconds()),
            "start_time": start_time.strftime("%Y-%m-%d %H:%M:%S"),
            "message_count": len(recent_messages),
            "recent_messages": recent_messages[:10],
            "my_chat_id": MY_CHAT_ID,
            "super_group_id": SUPER_GROUP_ID,
            "topics": topics,
            "selected_recipient": recipient,
            "selected_topic": topic,
            "send_success": success,
            "send_error": error_msg if not success else None,
        },
    )


@app.get("/dashboard/messages", response_class=HTMLResponse)
async def dashboard_messages(request: Request):
    return templates.TemplateResponse(
        "partials/messages.html",
        {
            "request": request,
            "recent_messages": recent_messages[:10],
        },
    )


@app.get("/dashboard/form", response_class=HTMLResponse)
async def dashboard_form(request: Request):
    topics = [(t.name, t.value) for t in Topic]
    return templates.TemplateResponse(
        "partials/topic_selector.html",
        {
            "request": request,
            "topics": topics,
            "selected_topic": Topic.DailyFinReport.value,
        },
    )


if os.environ.get("TESTING"):
    @app.post("/test/clear-messages")
    async def clear_messages():
        count = len(recent_messages)
        recent_messages.clear()
        return {"success": True, "cleared": count}
    
    @app.get("/test/messages")
    async def get_messages():
        return {"messages": recent_messages[:10], "count": len(recent_messages)}


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description="Telegram Bot with FastAPI")
    parser.add_argument("-l", "--log-file", type=str, help="Path to log file (with daily rotation, 7 days retention)")
    parser.add_argument("-p", "--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    args = parser.parse_args()

    setup_logging(args.log_file)

    uvicorn.run(app, host="0.0.0.0", port=args.port)
