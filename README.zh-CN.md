# Claude Code API Proxy

一个灵活的 API 代理服务器，用于将 Anthropic API 请求转换为 OpenAI 兼容格式，支持多种后端 API（如 NVIDIA、OpenAI、Azure 等）。

[English Documentation](README.md)

## 功能特性

- 🔄 **协议转换**：将 Anthropic API 格式转换为 OpenAI 兼容格式
- 🌐 **多后端支持**：支持 NVIDIA、OpenAI、Azure OpenAI 等多种 API 后端
- 🛠️ **工具调用**：完整支持 Anthropic 的工具调用（Tool Use）功能
- 📊 **流式响应**：支持流式和非流式响应
- 🔧 **模型别名**：自动将 Claude 模型别名映射到目标模型
- 📝 **日志记录**：详细的请求日志便于调试
- ⚡ **高性能**：基于 FastAPI 和 httpx 构建

## 安装

### 前置要求

- Python 3.8+
- pip

### 安装步骤

1. 克隆仓库：
```bash
git clone https://github.com/yourusername/nvidia-claude-proxy.git
cd nvidia-claude-proxy
```

2. 创建虚拟环境：
```bash
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# 或
.venv\Scripts\activate  # Windows
```

3. 安装依赖：
```bash
pip install -r requirements.txt
```

## 配置

### 基础配置

创建配置文件 `config.env`：

```bash
# API 后端配置
NVIDIA_API_KEY="your-api-key-here"
NVIDIA_OPENAI_BASE="https://integrate.api.nvidia.com/v1"

# 代理服务器配置
PROXY_HOST="127.0.0.1"
PROXY_PORT="18080"

# 默认模型
PROXY_DEFAULT_MODEL="z-ai/glm4.7"
CURRENT_MODEL="z-ai/glm4.7"

# 超时配置（可选）
PROXY_CONNECT_TIMEOUT="60"
PROXY_WRITE_TIMEOUT="60"
PROXY_READ_TIMEOUT=""
PROXY_DEFAULT_TIMEOUT="300"
```

### 适配其他 API

#### 1. OpenAI API

```bash
# config.env
NVIDIA_API_KEY="sk-your-openai-api-key"
NVIDIA_OPENAI_BASE="https://api.openai.com/v1"
PROXY_DEFAULT_MODEL="gpt-4"
CURRENT_MODEL="gpt-4"
```

#### 2. Azure OpenAI

```bash
# config.env
NVIDIA_API_KEY="your-azure-api-key"
NVIDIA_OPENAI_BASE="https://your-resource.openai.azure.com/openai/deployments/your-deployment"
PROXY_DEFAULT_MODEL="gpt-4"
CURRENT_MODEL="gpt-4"
```

#### 3. 其他兼容 OpenAI 格式的 API

```bash
# config.env
NVIDIA_API_KEY="your-api-key"
NVIDIA_OPENAI_BASE="https://your-api-endpoint.com/v1"
PROXY_DEFAULT_MODEL="your-model-name"
CURRENT_MODEL="your-model-name"
```

#### 4. 本地模型（如 vLLM、Ollama）

```bash
# config.env
NVIDIA_API_KEY="dummy-key"
NVIDIA_OPENAI_BASE="http://localhost:8000/v1"
PROXY_DEFAULT_MODEL="local-model"
CURRENT_MODEL="local-model"
```

## 使用方法

### 启动代理服务器

```bash
# 使用提供的脚本
./run-proxy.sh

# 或直接运行
python proxy.py
```

### 停止代理服务器

```bash
./stop-proxy.sh
```

### 启动 Claude Code

```bash
./run-claude.sh
```

### 手动配置 Claude Code

```bash
export ANTHROPIC_BASE_URL="http://127.0.0.1:18080"
export ANTHROPIC_API_KEY="local-proxy-key"
export ANTHROPIC_AUTH_TOKEN="local-proxy-token"

claude --model sonnet
```

### 模型别名映射

代理会自动将以下 Claude 模型别名映射到配置的目标模型：

- `sonnet` → `CURRENT_MODEL`
- `haiku` → `CURRENT_MODEL`
- `opus` → `CURRENT_MODEL`

例如，如果 `CURRENT_MODEL="gpt-4"`，则所有三个别名都会使用 GPT-4。

## API 端点

### 健康检查

```bash
GET /health
```

### 模型列表

```bash
GET /v1/models
```

### 计算令牌数

```bash
POST /v1/messages/count_tokens
```

### 发送消息

```bash
POST /v1/messages
```

## 支持的功能

### 消息格式

- ✅ 文本消息
- ✅ 系统提示
- ✅ 多轮对话
- ✅ 工具调用（Tool Use）
- ✅ 工具结果（Tool Result）

### 流式响应

- ✅ 文本流式输出
- ✅ 工具调用流式输出
- ✅ 完整的 SSE 事件支持

### 参数支持

- ✅ `model` - 模型选择
- ✅ `messages` - 消息列表
- ✅ `system` - 系统提示
- ✅ `max_tokens` - 最大输出令牌数
- ✅ `temperature` - 温度参数
- ✅ `stream` - 流式响应
- ✅ `stop_sequences` - 停止序列
- ✅ `tools` - 工具定义
- ✅ `tool_choice` - 工具选择策略

## 日志

代理服务器会记录详细的请求日志，包括：

- 请求参数
- 模型转换
- 工具调用
- 错误信息

日志文件位置：`$HOME/.nvidia-claude-proxy/proxy.log`

## 故障排除

### 代理无法启动

1. 检查虚拟环境是否正确安装
2. 检查依赖是否完整安装
3. 检查端口是否被占用

### API 调用失败

1. 检查 `NVIDIA_API_KEY` 是否正确
2. 检查 `NVIDIA_OPENAI_BASE` 是否正确
3. 查看日志文件获取详细错误信息

### 模型不支持

1. 确认目标 API 支持该模型
2. 检查模型名称是否正确
3. 查看目标 API 文档

## 开发

### 项目结构

```
nvidia-claude-proxy/
├── proxy.py           # 主代理服务器
├── requirements.txt   # Python 依赖
├── run-proxy.sh      # 启动脚本
├── stop-proxy.sh     # 停止脚本
├── run-claude.sh     # Claude Code 启动脚本
├── set-model.sh      # 模型设置脚本
└── README.md         # 英文文档
└── README.zh-CN.md   # 本文件（中文文档）
```

### 运行测试

```bash
# 健康检查
curl http://127.0.0.1:18080/health

# 模型列表
curl http://127.0.0.1:18080/v1/models

# 发送消息
curl -X POST http://127.0.0.1:18080/v1/messages \
  -H "Content-Type: application/json" \
  -H "x-api-key: local-proxy-key" \
  -d '{
    "model": "sonnet",
    "max_tokens": 1024,
    "messages": [
      {"role": "user", "content": "Hello!"}
    ]
  }'
```

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！

## 致谢

- Anthropic - Claude API
- NVIDIA - NVIDIA API
- FastAPI - Web 框架
- httpx - HTTP 客户端
