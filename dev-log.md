## 2026-02-22

- Fixed pyright linting errors in main.py (null checks for updater/message/chat, fixed unbound variable, fixed typo DailyFindReport → DailyFinReport)
- Added pyright linting rule to CLAUDE.md
- Changed uptime display from seconds to start date/time format (e.g., 2026-02-22 01:16:48)
- Suppressed httpx INFO logs by setting logging level to WARNING
- Added polling_status field to /health endpoint to check bot polling status
- Updated dashboard to poll /health every 10 minutes and display Running (green) or Down (red) status

## 2026-02-21

- Added `-l /path/to/log/file` argument to main.py using `argparse` with daily log rotation (TimedRotatingFileHandler) and 7-day retention
- Created run.sh bash script for bot lifecycle management (run, stop, status commands)
- Made log file path mandatory for the run command
- Moved PID file from project directory to /tmp/telegram-bot.pid
- Added optional `-p` port argument to run command (default 8000)
- Bot already configured to listen on 0.0.0.0 for LAN access
