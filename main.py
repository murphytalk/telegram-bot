import sys
from pathlib import Path
import asyncio
import logging
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Form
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

# Get projects directory (2 levels up from this file)
_projects_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_projects_dir))

from config import BOT_TOKEN, MY_CHAT_ID


# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# In-memory storage
recent_messages = []
start_time = datetime.now()
bot_status = "starting"

# Global application reference
app_telegram: Application | None = None


class SendMessageRequest(BaseModel):
    chat_id: str
    text: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    global app_telegram, bot_status

    # Initialize and start Telegram bot
    app_telegram = Application.builder().token(BOT_TOKEN).build()

    # Add handlers
    app_telegram.add_handler(CommandHandler("start", start_command))
    app_telegram.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
    )

    # Start polling in background
    await app_telegram.initialize()
    await app_telegram.start()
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
    await update.message.reply_text(
        "Hello! I'm your bot. Send me a message and I'll echo it back."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message:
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
    return {
        "status": "ok",
        "bot_status": bot_status,
        "uptime_seconds": (datetime.now() - start_time).total_seconds(),
    }


@app.post("/send")
async def send_message(req: SendMessageRequest):
    if not app_telegram:
        return {"error": "Bot not initialized"}, 500

    try:
        await app_telegram.bot.send_message(chat_id=req.chat_id, text=req.text)
        return {"success": True, "chat_id": req.chat_id}
    except Exception as e:
        return {"error": str(e)}, 400


# Dashboard Routes
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "bot_status": bot_status,
            "uptime_seconds": int((datetime.now() - start_time).total_seconds()),
            "message_count": len(recent_messages),
            "recent_messages": recent_messages[:10],
            "my_chat_id": MY_CHAT_ID,
        },
    )


@app.post("/dashboard/send", response_class=HTMLResponse)
async def dashboard_send(
    request: Request, chat_id: str = Form(...), text: str = Form(...)
):
    if not app_telegram:
        return HTMLResponse(
            "<div class='text-red-500'>Bot not initialized</div>", status_code=500
        )

    try:
        await app_telegram.bot.send_message(chat_id=chat_id, text=text)
        success = True
    except Exception as e:
        success = False
        error_msg = str(e)

    return templates.TemplateResponse(
        "partials/message_form.html",
        {
            "request": request,
            "bot_status": bot_status,
            "uptime_seconds": int((datetime.now() - start_time).total_seconds()),
            "message_count": len(recent_messages),
            "recent_messages": recent_messages[:10],
            "my_chat_id": MY_CHAT_ID,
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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
