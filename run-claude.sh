#!/usr/bin/env bash
set -euo pipefail

DIR="$HOME/.nvidia-claude-proxy"

if [ -f "$DIR/config.env" ]; then
  source "$DIR/config.env"
fi

if [ -f "$DIR/model.env" ]; then
  source "$DIR/model.env"
fi

: "${PROXY_HOST:=127.0.0.1}"
: "${PROXY_PORT:=18080}"
: "${CURRENT_MODEL:=z-ai/glm4.7}"

"$DIR/run-proxy.sh"

export ANTHROPIC_BASE_URL="http://$PROXY_HOST:$PROXY_PORT"
export ANTHROPIC_API_KEY="local-proxy-key"
export ANTHROPIC_AUTH_TOKEN="local-proxy-token"

# 把三个内建别名都映射到 glm4.7
export ANTHROPIC_DEFAULT_SONNET_MODEL="$CURRENT_MODEL"
export ANTHROPIC_DEFAULT_SONNET_MODEL_NAME="GLM-4.7 via NVIDIA"
export ANTHROPIC_DEFAULT_SONNET_MODEL_DESCRIPTION="GLM-4.7 routed through local Anthropic-compatible proxy"
export ANTHROPIC_DEFAULT_SONNET_MODEL_SUPPORTED_CAPABILITIES="thinking,adaptive_thinking,interleaved_thinking"

export ANTHROPIC_DEFAULT_HAIKU_MODEL="$CURRENT_MODEL"
export ANTHROPIC_DEFAULT_HAIKU_MODEL_NAME="GLM-4.7 via NVIDIA"
export ANTHROPIC_DEFAULT_HAIKU_MODEL_DESCRIPTION="GLM-4.7 routed through local Anthropic-compatible proxy"
export ANTHROPIC_DEFAULT_HAIKU_MODEL_SUPPORTED_CAPABILITIES="thinking,adaptive_thinking,interleaved_thinking"

export ANTHROPIC_DEFAULT_OPUS_MODEL="$CURRENT_MODEL"
export ANTHROPIC_DEFAULT_OPUS_MODEL_NAME="GLM-4.7 via NVIDIA"
export ANTHROPIC_DEFAULT_OPUS_MODEL_DESCRIPTION="GLM-4.7 routed through local Anthropic-compatible proxy"
export ANTHROPIC_DEFAULT_OPUS_MODEL_SUPPORTED_CAPABILITIES="thinking,adaptive_thinking,interleaved_thinking"

# 可选：保留 custom option 仅用于调试
export ANTHROPIC_CUSTOM_MODEL_OPTION="$CURRENT_MODEL"
export ANTHROPIC_CUSTOM_MODEL_OPTION_NAME="Debug custom: $CURRENT_MODEL"
export ANTHROPIC_CUSTOM_MODEL_OPTION_DESCRIPTION="Debug-only custom model option"

echo "ANTHROPIC_BASE_URL=$ANTHROPIC_BASE_URL"
echo "CURRENT_MODEL=$CURRENT_MODEL"
echo "Pinned sonnet -> $ANTHROPIC_DEFAULT_SONNET_MODEL"
echo "Pinned haiku  -> $ANTHROPIC_DEFAULT_HAIKU_MODEL"
echo "Pinned opus   -> $ANTHROPIC_DEFAULT_OPUS_MODEL"

if command -v claude >/dev/null 2>&1; then
  exec claude --model sonnet
elif command -v claude-code >/dev/null 2>&1; then
  exec claude-code --model sonnet
else
  echo "未找到 claude 或 claude-code 命令"
  exit 1
fi
