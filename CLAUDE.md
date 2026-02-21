# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Application

```bash
# Activate virtual environment first
source .venv/bin/activate.fish

# Run the application
python main.py

# Or run with uvicorn directly
uvicorn main:app --host 0.0.0.0 --port 8000
```

The bot runs on port 8000. Long polling is used (no webhooks) - works behind firewalls without public IP.

## Architecture

**FastAPI + python-telegram-bot** - The app combines a REST API/web dashboard with a Telegram bot in a single process.

- `main.py` - FastAPI app with Telegram polling in lifespan context. Handles routing, message sending, DataFrame rendering.
- `config.py` - Imports from `finance_scraper` project (parent directory). Defines bot token, chat IDs, Topic enum.
- `commands.py` - Bot commands using decorator registry pattern. Add new commands with `@register_command`.

**Web Dashboard:**
- Root route `/` serves main dashboard
- HTMX for dynamic partial page updates (topic selection, message submission)
- Tailwind CSS via CDN for styling
- Jinja2 templates in `templates/` directory

**REST API:**
- `GET /health` - Health check with bot status and uptime
- `POST /send` - Send message via API (expects `{"chat_id": "...", "text": "..."}`)

**Message Sending:**
- `send_msg()` in main.py handles MarkdownV2 formatting
- Supports optional pandas DataFrame - renders as ASCII table + matplotlib image
- Uses `message_thread_id` for group topics (omit for direct messages)

## Configuration

Configuration is imported from `finance_scraper` package (parent directory). Required keys in that config:
- `telegram.bot.token` - Bot API token
- `telegram.bot.my_chat_id` - User's chat ID for direct messages

Group chat and topics are defined in `config.py`:
- `SUPER_GROUP_ID` - Group chat ID
- `Topic` enum - Message thread IDs for group topics

## Linting

Use `pyright` to lint Python files when requested.
