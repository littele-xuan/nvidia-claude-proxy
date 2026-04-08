#!/usr/bin/env bash
set -euo pipefail

DIR="$HOME/.nvidia-claude-proxy"
PID_FILE="$DIR/proxy.pid"
LOG_FILE="$DIR/proxy.log"
LOG_OLD="$DIR/proxy.log.prev"

mkdir -p "$DIR"

if [ -f "$DIR/config.env" ]; then
  # shellcheck disable=SC1090
  source "$DIR/config.env"
fi

if [ -f "$DIR/model.env" ]; then
  # shellcheck disable=SC1090
  source "$DIR/model.env"
fi

if [ -f "$PID_FILE" ]; then
  OLD_PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [ -n "${OLD_PID:-}" ] && kill -0 "$OLD_PID" 2>/dev/null; then
    echo "代理已经在运行中，PID=$OLD_PID"
    echo "日志文件: $LOG_FILE"
    exit 0
  else
    rm -f "$PID_FILE"
  fi
fi

if [ ! -d "$DIR/.venv" ]; then
  echo "未找到虚拟环境: $DIR/.venv"
  echo "请先执行:"
  echo "  python3 -m venv $DIR/.venv"
  echo "  source $DIR/.venv/bin/activate"
  echo "  pip install fastapi uvicorn httpx"
  exit 1
fi

source "$DIR/.venv/bin/activate"

: "${NVIDIA_API_KEY:?请先在 $DIR/config.env 中设置 NVIDIA_API_KEY}"
: "${NVIDIA_OPENAI_BASE:=https://integrate.api.nvidia.com/v1}"
: "${PROXY_HOST:=127.0.0.1}"
: "${PROXY_PORT:=18080}"
: "${CURRENT_MODEL:=z-ai/glm4.7}"

if [ -f "$LOG_FILE" ]; then
  cp "$LOG_FILE" "$LOG_OLD" || true
fi
: > "$LOG_FILE"

nohup env \
  NVIDIA_API_KEY="$NVIDIA_API_KEY" \
  NVIDIA_OPENAI_BASE="$NVIDIA_OPENAI_BASE" \
  PROXY_HOST="$PROXY_HOST" \
  PROXY_PORT="$PROXY_PORT" \
  PROXY_DEFAULT_MODEL="$CURRENT_MODEL" \
  CURRENT_MODEL="$CURRENT_MODEL" \
  python "$DIR/proxy.py" >> "$LOG_FILE" 2>&1 &

PID=$!
echo "$PID" > "$PID_FILE"

sleep 2

if kill -0 "$PID" 2>/dev/null; then
  echo "代理启动成功"
  echo "PID: $PID"
  echo "地址: http://$PROXY_HOST:$PROXY_PORT"
  echo "日志: $LOG_FILE"
else
  echo "代理启动失败，请检�:"
  echo "  $LOG_FILE"
  exit 1
fi
