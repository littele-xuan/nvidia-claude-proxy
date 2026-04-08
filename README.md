# Claude Code API Proxy

A flexible API proxy server that converts Anthropic API requests to OpenAI-compatible format, supporting multiple backend APIs (NVIDIA, OpenAI, Azure, etc.).

[中文文档](README.zh-CN.md)

## Features

- 🔄 **Protocol Conversion**: Converts Anthropic API format to OpenAI-compatible format
- 🌐 **Multi-Backend Support**: Supports NVIDIA, OpenAI, Azure OpenAI, and other API backends
- 🛠️ **Tool Calling**: Full support for Anthropic's Tool Use functionality
- 📊 **Streaming Response**: Supports both streaming and non-streaming responses
- 🔧 **Model Aliases**: Automatically maps Claude model aliases to target models
- 📝 **Logging**: Detailed request logging for debugging
- ⚡ **High Performance**: Built with FastAPI and httpx

## Installation

### Prerequisites

- Python 3.8+
- pip

### Installation Steps

1. Clone the repository:
```bash
git clone https://github.com/yourusername/nvidia-claude-proxy.git
cd nvidia-claude-proxy
```

2. Create a virtual environment:
```bash
python3 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate  # Windows
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Configuration

### Basic Configuration

Create a configuration file `config.env`:

```bash
# API Backend Configuration
NVIDIA_API_KEY="your-api-key-here"
NVIDIA_OPENAI_BASE="https://integrate.api.nvidia.com/v1"

# Proxy Server Configuration
PROXY_HOST="127.0.0.1"
PROXY_PORT="18080"

# Default Model
PROXY_DEFAULT_MODEL="z-ai/glm4.7"
CURRENT_MODEL="z-ai/glm4.7"

# Timeout Configuration (Optional)
PROXY_CONNECT_TIMEOUT="60"
PROXY_WRITE_TIMEOUT="60"
PROXY_READ_TIMEOUT=""
PROXY_DEFAULT_TIMEOUT="300"
```

### Adapting to Other APIs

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

#### 3. Other OpenAI-Compatible APIs

```bash
# config.env
NVIDIA_API_KEY="your-api-key"
NVIDIA_OPENAI_BASE="https://your-api-endpoint.com/v1"
PROXY_DEFAULT_MODEL="your-model-name"
CURRENT_MODEL="your-model-name"
```

#### 4. Local Models (vLLM, Ollama, etc.)

```bash
# config.env
NVIDIA_API_KEY="dummy-key"
NVIDIA_OPENAI_BASE="http://localhost:8000/v1"
PROXY_DEFAULT_MODEL="local-model"
CURRENT_MODEL="local-model"
```

## Usage

### Start the Proxy Server

```bash
# Using the provided script
./run-proxy.sh

# Or run directly
python proxy.py
```

### Stop the Proxy Server

```bash
./stop-proxy.sh
```

### Start Claude Code

```bash
./run-claude.sh
```

### Manual Configuration for Claude Code

```bash
export ANTHROPIC_BASE_URL="http://127.0.0.1:18080"
export ANTHROPIC_API_KEY="local-proxy-key"
export ANTHROPIC_AUTH_TOKEN="local-proxy-token"

claude --model sonnet
```

### Model Alias Mapping

The proxy automatically maps the following Claude model aliases to the configured target model:

- `sonnet` → `CURRENT_MODEL`
- `haiku` → `CURRENT_MODEL`
- `opus` → `CURRENT_MODEL`

For example, if `CURRENT_MODEL="gpt-4"`, all three aliases will use GPT-4.

## API Endpoints

### Health Check

```bash
GET /health
```

### Model List

```bash
GET /v1/models
```

### Count Tokens

```bash
POST /v1/messages/count_tokens
```

### Send Message

```bash
POST /v1/messages
```

## Supported Features

### Message Format

- ✅ Text messages
- ✅ System prompts
- ✅ Multi-turn conversations
- ✅ Tool calling (Tool Use)
- ✅ Tool results (Tool Result)

### Streaming Response

- ✅ Text streaming output
- ✅ Tool calling streaming output
- ✅ Full SSE event support

### Parameter Support

- ✅ `model` - Model selection
- ✅ `messages` - Message list
- ✅ `system` - System prompt
- ✅ `max_tokens` - Maximum output tokens
- ✅ `temperature` - Temperature parameter
- ✅ `stream` - Streaming response
- ✅ `stop_sequences` - Stop sequences
- ✅ `tools` - Tool definitions
- ✅ `tool_choice` - Tool selection strategy

## Logging

The proxy server logs detailed request information, including:

- Request parameters
- Model conversion
- Tool calls
- Error messages

Log file location: `$HOME/.nvidia-claude-proxy/proxy.log`

## Troubleshooting

### Proxy Won't Start

1. Check if the virtual environment is properly installed
2. Check if all dependencies are installed
3. Check if the port is already in use

### API Calls Fail

1. Check if `NVIDIA_API_KEY` is correct
2. Check if `NVIDIA_OPENAI_BASE` is correct
3. Check the log file for detailed error messages

### Model Not Supported

1. Confirm that the target API supports the model
2. Check if the model name is correct
3. Refer to the target API documentation

## Development

### Project Structure

```
nvidia-claude-proxy/
├── proxy.py           # Main proxy server
├── requirements.txt   # Python dependencies
├── run-proxy.sh      # Start script
├── stop-proxy.sh     # Stop script
├── run-claude.sh     # Claude Code start script
├── set-model.sh      # Model setup script
└── README.md         # This file
```

### Running Tests

```bash
# Health check
curl http://127.0.0.1:18080/health

# Model list
curl http://127.0.0.1:18080/v1/models

# Send message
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

## License

MIT License

## Contributing

Issues and Pull Requests are welcome!

## Acknowledgments

- Anthropic - Claude API
- NVIDIA - NVIDIA API
- FastAPI - Web framework
- httpx - HTTP client
