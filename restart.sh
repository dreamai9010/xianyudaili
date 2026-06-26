#!/bin/bash
# 安全重启 XianyuAutoAgent
# 用法: bash restart.sh   或   ./restart.sh
set -u

cd "$(dirname "$0")" || exit 1

PY=".venv/bin/python"
MATCH="[.]venv/bin/python main.py"   # 正则首字符用 [.] 避免匹配到本脚本自身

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

echo "==> 启动新进程..."
setsid "$PY" main.py > nohup.out 2>&1 < /dev/null &
disown

# 等待启动并检查
sleep 6
PID=$(pgrep -f "$MATCH")
if [ -n "$PID" ]; then
    echo "==> 已启动, PID: $PID"
    echo "------ 最近日志 ------"
    tail -6 nohup.out
else
    echo "==> 启动失败！日志如下："
    tail -15 nohup.out
    exit 1
fi
