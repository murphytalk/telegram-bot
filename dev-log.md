## 2026-02-22

- Fixed pyright linting errors in main.py (null checks for updater/message/chat, fixed unbound variable, fixed typo DailyFindReport → DailyFinReport)
- Added pyright linting rule to CLAUDE.md
- Changed uptime display from seconds to start date/time format (e.g., 2026-02-22 01:16:48)
- Suppressed httpx INFO logs by setting logging level to WARNING
- Added polling_status field to /health endpoint to check bot polling status
- Updated dashboard to poll /health every 10 minutes and display Running (green) or Down (red) status
- Added Alert topic (value=3) to Topic enum in config.py
- Changed /send handler: chat_id fixed to SUPER_GROUP_ID, topic mandatory, added sendToMe bool field
- Added log_sent_message decorator to automatically log sent messages to recent_messages
- Created unit tests (tests/test_send.py) for /send endpoint with 9 test cases
- Created Playwright frontend tests (tests/test_frontend.py) for dashboard message functionality
- Added TESTING env var and /test/clear-messages endpoint for test support
- Configured Playwright to use system Chrome at /usr/bin/google-chrome-stable
- Created requirements-test.txt with pytest, playwright, requests
- Fixed dashboard auto-update: form submission now triggers HTMX refresh of messages list
- Fixed index.html template to display topic and direction indicator (matching messages.html)
- Added link to Swagger docs at /docs from dashboard
- Added periodic polling (every 5 seconds) to auto-refresh messages list for API sends

## 2026-02-21

- Added `-l /path/to/log/file` argument to main.py using `argparse` with daily log rotation (TimedRotatingFileHandler) and 7-day retention
- Created run.sh bash script for bot lifecycle management (run, stop, status commands)
- Made log file path mandatory for the run command
- Moved PID file from project directory to /tmp/telegram-bot.pid
- Added optional `-p` port argument to run command (default 8000)
- Bot already configured to listen on 0.0.0.0 for LAN access
