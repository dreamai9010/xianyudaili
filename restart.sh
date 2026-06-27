#!/bin/bash
# 安全重启 XianyuAutoAgent
# 用法: bash restart.sh   或   ./restart.sh
set -u

cd "$(dirname "$0")" || exit 1

PY=".venv/bin/python"
MATCH="[.]venv/bin/python main.py"   # 正则首字符用 [.] 避免匹配到本脚本自身

# 日志：按日期分文件 + 追加（不再覆盖，保留历史用于排查风控）
LOG_DIR="logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/run-$(date +%Y%m%d).log"
LOG_RETAIN_DAYS=14   # 自动清理超过此天数的旧日志

echo "==> 停止旧进程..."
pkill -f "$MATCH" 2>/dev/null
# 等待退出，最多 10 秒
for i in $(seq 1 10); do
    if ! pgrep -f "$MATCH" >/dev/null; then
        break
    fi
    sleep 1
done
# 仍未退出则强杀
if pgrep -f "$MATCH" >/dev/null; then
    echo "==> 进程未响应，强制结束..."
    pkill -9 -f "$MATCH" 2>/dev/null
    sleep 1
fi

# 清理过期日志
find "$LOG_DIR" -name 'run-*.log' -type f -mtime +"$LOG_RETAIN_DAYS" -delete 2>/dev/null

# 启动分隔标记，便于区分每次重启的日志段
{
    echo ""
    echo "========================================================"
    echo "==== 重启于 $(date '+%Y-%m-%d %H:%M:%S') ===="
    echo "========================================================"
} >> "$LOG_FILE"

echo "==> 启动新进程... (日志: $LOG_FILE)"
setsid "$PY" main.py >> "$LOG_FILE" 2>&1 < /dev/null &
disown

# 等待启动并检查
sleep 6
PID=$(pgrep -f "$MATCH")
if [ -n "$PID" ]; then
    echo "==> 已启动, PID: $PID"
    echo "------ 最近日志 ------"
    tail -6 "$LOG_FILE"
else
    echo "==> 启动失败！日志如下："
    tail -15 "$LOG_FILE"
    exit 1
fi
