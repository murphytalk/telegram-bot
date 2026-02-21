## 2026-02-21

- Added `-l /path/to/log/file` argument to main.py using `argparse` with daily log rotation (TimedRotatingFileHandler) and 7-day retention
- Created run.sh bash script for bot lifecycle management (run, stop, status commands)
- Made log file path mandatory for the run command
- Moved PID file from project directory to /tmp/telegram-bot.pid
- Added optional `-p` port argument to run command (default 8000)
- Bot already configured to listen on 0.0.0.0 for LAN access
