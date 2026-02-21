#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="/tmp/telegram-bot.pid"
LOG_FILE=""
PORT=""

get_pid() {
    if [[ -f "$PID_FILE" ]]; then
        cat "$PID_FILE"
    fi
}

is_running() {
    local pid
    pid=$(get_pid)
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
        return 0
    fi
    return 1
}

cmd_run() {
    if [[ -z "$LOG_FILE" ]]; then
        echo "Error: log file path is required for 'run' command"
        echo "Usage: $0 run -l /path/to/log/file [-p port]"
        exit 1
    fi

    if is_running; then
        echo "Bot is already running (PID: $(get_pid))"
        exit 0
    fi

    # Build command args
    local args=("-l" "$LOG_FILE")
    if [[ -n "$PORT" ]]; then
        args+=("-p" "$PORT")
    fi

    # Activate virtual environment and start bot
    source "$SCRIPT_DIR/.venv/bin/activate.fish" 2>/dev/null || source "$SCRIPT_DIR/.venv/bin/activate"

    cd "$SCRIPT_DIR"
    python main.py "${args[@]}" &
    echo $! > "$PID_FILE"

    echo "Bot started (PID: $(get_pid))"
    echo "Log file: $LOG_FILE"
    if [[ -n "$PORT" ]]; then
        echo "Port: $PORT"
    fi
}

cmd_stop() {
    if ! is_running; then
        echo "Bot is not running"
        rm -f "$PID_FILE"
        exit 0
    fi

    kill "$(get_pid)" 2>/dev/null || true
    rm -f "$PID_FILE"
    echo "Bot stopped"
}

cmd_status() {
    if is_running; then
        echo "Bot is running (PID: $(get_pid))"
    else
        echo "Bot is not running"
    fi
}

# Parse arguments
COMMAND=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        run|stop|status)
            COMMAND="$1"
            ;;
        -l)
            shift
            LOG_FILE="$1"
            ;;
        -p|--port)
            shift
            PORT="$1"
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
    shift
done

if [[ -z "$COMMAND" ]]; then
    echo "Usage: $0 {run|stop|status} [-l /path/to/log/file]"
    exit 1
fi

case "$COMMAND" in
    run)   cmd_run ;;
    stop)  cmd_stop ;;
    status) cmd_status ;;
esac
