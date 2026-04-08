#!/usr/bin/env bash
set -euo pipefail

MODEL="${1:-}"
if [ -z "$MODEL" ]; then
  echo "用法: $0 <model_name>"
  echo "示例: $0 z-ai/glm4.7"
  exit 1
fi

mkdir -p ~/.nvidia-claude-proxy
cat > ~/.nvidia-claude-proxy/model.env <<EOF
export CURRENT_MODEL="$MODEL"
EOF

echo "当前模型已设置为: $MODEL"
