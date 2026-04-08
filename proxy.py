#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import os
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response, StreamingResponse

app = FastAPI()

NVIDIA_BASE = os.getenv("NVIDIA_OPENAI_BASE", "https://integrate.api.nvidia.com/v1").rstrip("/")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
DEFAULT_MODEL = os.getenv("PROXY_DEFAULT_MODEL", "z-ai/glm4.7")
HOST = os.getenv("PROXY_HOST", "127.0.0.1")
PORT = int(os.getenv("PROXY_PORT", "18080"))

CONNECT_TIMEOUT = float(os.getenv("PROXY_CONNECT_TIMEOUT", "60"))
WRITE_TIMEOUT = float(os.getenv("PROXY_WRITE_TIMEOUT", "60"))
READ_TIMEOUT = os.getenv("PROXY_READ_TIMEOUT", "")
DEFAULT_TIMEOUT = float(os.getenv("PROXY_DEFAULT_TIMEOUT", "300"))
if READ_TIMEOUT.strip():
    READ_TIMEOUT_VALUE: Optional[float] = float(READ_TIMEOUT)
else:
    READ_TIMEOUT_VALUE = None


def log_event(event: str, **kwargs: Any) -> None:
    payload = {"event": event, **kwargs}
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def sse(event: Optional[str], data: Dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    if event:
        return f"event: {event}\ndata: {payload}\n\n"
    return f"data: {payload}\n\n"


def safe_json_loads(text: str, fallback: Any) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return fallback


def safe_get_text_from_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(item.get("text", ""))
                elif item.get("type") == "tool_result":
                    tr_content = item.get("content")
                    if isinstance(tr_content, str):
                        parts.append(tr_content)
                    elif isinstance(tr_content, list):
                        for sub in tr_content:
                            if isinstance(sub, dict) and sub.get("type") == "text":
                                parts.append(sub.get("text", ""))
                else:
                    parts.append(json.dumps(item, ensure_ascii=False))
            else:
                parts.append(str(item))
        return "\n".join([p for p in parts if p])
    return str(content or "")


def estimate_tokens_from_messages(messages: List[Dict[str, Any]], system: Any = None, tools: Any = None) -> int:
    parts: List[str] = []

    if system:
        if isinstance(system, str):
            parts.append(system)
        elif isinstance(system, list):
            for item in system:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(item.get("text", ""))

    for msg in messages or []:
        parts.append(str(msg.get("role", "")))
        content = msg.get("content", "")

        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            for item in content:
                if not isinstance(item, dict):
                    parts.append(str(item))
                    continue
                typ = item.get("type")
                if typ == "text":
                    parts.append(item.get("text", ""))
                elif typ == "tool_use":
                    parts.append(item.get("id", ""))
                    parts.append(item.get("name", ""))
                    parts.append(json.dumps(item.get("input", {}), ensure_ascii=False))
                elif typ == "tool_result":
                    parts.append(item.get("tool_use_id", ""))
                    tr_content = item.get("content")
                    if isinstance(tr_content, str):
                        parts.append(tr_content)
                    elif isinstance(tr_content, list):
                        for sub in tr_content:
                            if isinstance(sub, dict) and sub.get("type") == "text":
                                parts.append(sub.get("text", ""))
                            else:
                                parts.append(json.dumps(sub, ensure_ascii=False))
                    else:
                        parts.append(json.dumps(tr_content, ensure_ascii=False))

    if tools:
        parts.append(json.dumps(tools, ensure_ascii=False))

    joined = "\n".join([p for p in parts if p])
    if not joined:
        return 1

    # 比原来更保守一点，避免复杂 skill 被低估
    return max(1, len(joined) // 3)


def extract_system_text(system: Any) -> Optional[str]:
    if not system:
        return None
    if isinstance(system, str):
        return system
    if isinstance(system, list):
        parts: List[str] = []
        for item in system:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
        text = "\n".join([p for p in parts if p]).strip()
        return text or None
    return str(system)


def normalize_tool_result_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
            else:
                parts.append(json.dumps(item, ensure_ascii=False))
        return "\n".join([p for p in parts if p])
    if content is None:
        return ""
    return json.dumps(content, ensure_ascii=False)


def anthropic_tools_to_openai_tools(tools: Any) -> Optional[List[Dict[str, Any]]]:
    if not isinstance(tools, list):
        return None

    out: List[Dict[str, Any]] = []
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        name = tool.get("name")
        if not name:
            continue
        description = tool.get("description", "")
        schema = tool.get("input_schema") or {"type": "object", "properties": {}}
        out.append({
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": schema,
            },
        })
    return out or None


def anthropic_tool_choice_to_openai(tool_choice: Any) -> Any:
    if tool_choice is None:
        return None

    if isinstance(tool_choice, str):
        if tool_choice in {"auto", "none", "required"}:
            return tool_choice
        return None

    if isinstance(tool_choice, dict):
        typ = tool_choice.get("type")
        if typ in {"auto", "none", "required"}:
            return typ
        if typ == "tool":
            name = tool_choice.get("name")
            if name:
                return {
                    "type": "function",
                    "function": {"name": name},
                }
    return None


def anthropic_message_to_openai_messages(message: Dict[str, Any]) -> List[Dict[str, Any]]:
    role = message.get("role", "user")
    content = message.get("content", "")

    if isinstance(content, str):
        return [{"role": role, "content": str(content or "")}]

    if not isinstance(content, list):
        return [{"role": role, "content": safe_get_text_from_content(content)}]

    if role == "user":
        text_parts: List[str] = []
        out: List[Dict[str, Any]] = []

        for block in content:
            if not isinstance(block, dict):
                text_parts.append(str(block))
                continue

            typ = block.get("type")
            if typ == "text":
                text_parts.append(block.get("text", ""))
            elif typ == "tool_result":
                if text_parts:
                    out.append({
                        "role": "user",
                        "content": "\n".join([p for p in text_parts if p]),
                    })
                    text_parts = []

                out.append({
                    "role": "tool",
                    "tool_call_id": block.get("tool_use_id", ""),
                    "content": normalize_tool_result_content(block.get("content")),
                })
            else:
                text_parts.append(json.dumps(block, ensure_ascii=False))

        if text_parts:
            out.append({
                "role": "user",
                "content": "\n".join([p for p in text_parts if p]),
            })

        return out or [{"role": "user", "content": ""}]

    if role == "assistant":
        text_parts: List[str] = []
        tool_calls: List[Dict[str, Any]] = []

        for idx, block in enumerate(content):
            if not isinstance(block, dict):
                text_parts.append(str(block))
                continue

            typ = block.get("type")
            if typ == "text":
                text_parts.append(block.get("text", ""))
            elif typ == "tool_use":
                tool_calls.append({
                    "id": block.get("id") or f"toolu_{uuid.uuid4().hex[:24]}",
                    "type": "function",
                    "function": {
                        "name": block.get("name", f"tool_{idx}"),
                        "arguments": json.dumps(block.get("input", {}), ensure_ascii=False),
                    },
                })
            else:
                text_parts.append(json.dumps(block, ensure_ascii=False))

        msg: Dict[str, Any] = {
            "role": "assistant",
            "content": "\n".join([p for p in text_parts if p]) if text_parts else "",
        }
        if tool_calls:
            msg["tool_calls"] = tool_calls
        return [msg]

    return [{"role": role, "content": safe_get_text_from_content(content)}]


def anthropic_to_openai_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for msg in messages or []:
        out.extend(anthropic_message_to_openai_messages(msg))
    return out


def build_openai_request(anthropic_req: Dict[str, Any]) -> Dict[str, Any]:
    model = anthropic_req.get("model") or os.getenv("CURRENT_MODEL") or DEFAULT_MODEL

    # 兜底：如果 Claude Code 传来内建别名或具体 Claude 模型名，
    # 统一改写到当前 NVIDIA 可用模型，避免上游 404。
    if isinstance(model, str):
        lower_model = model.lower()
        if (
            lower_model == "sonnet"
            or lower_model == "haiku"
            or lower_model == "opus"
            or lower_model.startswith("claude-sonnet")
            or lower_model.startswith("claude-haiku")
            or lower_model.startswith("claude-opus")
        ):
            original_model = model
            model = os.getenv("CURRENT_MODEL") or DEFAULT_MODEL
            log_event("model_alias_rewritten", original_model=original_model, rewritten_model=model)
    messages = anthropic_req.get("messages", [])
    system = anthropic_req.get("system")
    max_tokens = anthropic_req.get("max_tokens", 4096)
    temperature = anthropic_req.get("temperature")
    stream = anthropic_req.get("stream", False)
    stop_sequences = anthropic_req.get("stop_sequences")
    metadata = anthropic_req.get("metadata")
    tools = anthropic_tools_to_openai_tools(anthropic_req.get("tools"))
    tool_choice = anthropic_tool_choice_to_openai(anthropic_req.get("tool_choice"))

    oa_messages: List[Dict[str, Any]] = []

    system_text = extract_system_text(system)
    if system_text:
        oa_messages.append({"role": "system", "content": system_text})

    oa_messages.extend(anthropic_to_openai_messages(messages))

    payload: Dict[str, Any] = {
        "model": model,
        "messages": oa_messages,
        "stream": stream,
        "max_tokens": max_tokens,
    }

    if temperature is not None:
        payload["temperature"] = temperature
    if stop_sequences:
        payload["stop"] = stop_sequences
    if metadata is not None:
        payload["metadata"] = metadata
    if tools:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice

    return payload


def extract_text_from_openai_message(message: Dict[str, Any]) -> str:
    content = message.get("content")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(item.get("text", ""))
                elif item.get("type") == "output_text":
                    parts.append(item.get("text", ""))
            else:
                parts.append(str(item))
        return "\n".join([p for p in parts if p])

    reasoning = message.get("reasoning_content")
    if isinstance(reasoning, str) and reasoning.strip():
        return reasoning

    return ""


def build_tool_use_block_from_tool_call(tool_call: Dict[str, Any], fallback_idx: int = 0) -> Dict[str, Any]:
    function = tool_call.get("function") or {}
    arguments = function.get("arguments", "{}")
    parsed_args = safe_json_loads(arguments, {})

    if not isinstance(parsed_args, dict):
        parsed_args = {"_raw": parsed_args}

    return {
        "type": "tool_use",
        "id": tool_call.get("id") or f"toolu_{uuid.uuid4().hex[:24]}",
        "name": function.get("name") or f"tool_{fallback_idx}",
        "input": parsed_args,
    }


def openai_json_to_anthropic(data: Dict[str, Any], model: str) -> Dict[str, Any]:
    msg_id = f"msg_{uuid.uuid4().hex}"
    usage = data.get("usage", {}) or {}
    choices = data.get("choices", []) or []

    content_blocks: List[Dict[str, Any]] = []
    stop_reason = "end_turn"

    if choices:
        choice = choices[0] or {}
        message = choice.get("message", {}) or {}

        text = extract_text_from_openai_message(message)
        if text:
            content_blocks.append({"type": "text", "text": text})

        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            for idx, tc in enumerate(tool_calls):
                content_blocks.append(build_tool_use_block_from_tool_call(tc, idx))
            stop_reason = "tool_use"
        else:
            finish_reason = choice.get("finish_reason")
            if finish_reason == "tool_calls":
                stop_reason = "tool_use"
            elif finish_reason == "length":
                stop_reason = "max_tokens"
            else:
                stop_reason = "end_turn"

    return {
        "id": msg_id,
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content_blocks,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
        },
    }


class StreamState:
    def __init__(self, model: str):
        self.message_id = f"msg_{uuid.uuid4().hex}"
        self.model = model
        self.output_tokens = 0

        self.text_started = False
        self.text_closed = False
        self.text_index: Optional[int] = None

        self.tool_indexes: Dict[int, int] = {}
        self.tool_started: Dict[int, bool] = {}
        self.tool_ids: Dict[int, str] = {}
        self.tool_names: Dict[int, str] = {}
        self.tool_args_parts: Dict[int, List[str]] = {}

        self.next_content_index = 0


def alloc_content_index(state: StreamState) -> int:
    idx = state.next_content_index
    state.next_content_index += 1
    return idx


def map_finish_reason(finish_reason: Optional[str], saw_tool: bool) -> str:
    if saw_tool or finish_reason == "tool_calls":
        return "tool_use"
    if finish_reason == "length":
        return "max_tokens"
    return "end_turn"


async def openai_stream_to_anthropic(resp: httpx.Response, model: str) -> AsyncGenerator[str, None]:
    state = StreamState(model)

    yield sse("message_start", {
        "type": "message_start",
        "message": {
            "id": state.message_id,
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {
                "input_tokens": 0,
                "output_tokens": 0,
            },
        },
    })

    saw_tool = False
    finish_reason_final: Optional[str] = None

    async for raw_line in resp.aiter_lines():
        if not raw_line:
            continue

        line = raw_line.strip()
        if not line.startswith("data:"):
            continue

        data_str = line[5:].strip()
        if data_str == "[DONE]":
            break

        try:
            chunk = json.loads(data_str)
        except Exception:
            continue

        usage = chunk.get("usage") or {}
        state.output_tokens = usage.get("completion_tokens", state.output_tokens)

        choices = chunk.get("choices", []) or []
        if not choices:
            continue

        choice = choices[0] or {}
        delta = choice.get("delta", {}) or {}
        finish_reason = choice.get("finish_reason")
        if finish_reason:
            finish_reason_final = finish_reason

        text_piece = ""
        content = delta.get("content")
        if isinstance(content, str):
            text_piece = content
        elif isinstance(content, list):
            for item in content:
                if isinstance(item, dict):
                    if item.get("type") == "text":
                        text_piece += item.get("text", "")
                    elif item.get("type") == "output_text":
                        text_piece += item.get("text", "")

        reasoning = delta.get("reasoning_content")
        if not text_piece and isinstance(reasoning, str):
            text_piece = reasoning

        if text_piece:
            if not state.text_started:
                state.text_index = alloc_content_index(state)
                yield sse("content_block_start", {
                    "type": "content_block_start",
                    "index": state.text_index,
                    "content_block": {
                        "type": "text",
                        "text": "",
                    },
                })
                state.text_started = True

            yield sse("content_block_delta", {
                "type": "content_block_delta",
                "index": state.text_index,
                "delta": {
                    "type": "text_delta",
                    "text": text_piece,
                },
            })

        tool_calls = delta.get("tool_calls") or []
        if tool_calls:
            log_event("upstream_tool_calls_delta", tool_calls_count=len(tool_calls), raw=tool_calls)

        if tool_calls and state.text_started and not state.text_closed:
            yield sse("content_block_stop", {
                "type": "content_block_stop",
                "index": state.text_index,
            })
            state.text_closed = True

        for tc in tool_calls:
            saw_tool = True
            tc_idx = tc.get("index", 0)

            if tc_idx not in state.tool_indexes:
                state.tool_indexes[tc_idx] = alloc_content_index(state)
                state.tool_started[tc_idx] = False
                state.tool_args_parts[tc_idx] = []

            content_index = state.tool_indexes[tc_idx]

            tc_id = tc.get("id")
            if tc_id:
                state.tool_ids[tc_idx] = tc_id

            function = tc.get("function") or {}
            fn_name = function.get("name")
            if fn_name:
                state.tool_names[tc_idx] = fn_name

            fn_args = function.get("arguments")
            if isinstance(fn_args, str) and fn_args:
                state.tool_args_parts[tc_idx].append(fn_args)

            if not state.tool_started[tc_idx]:
                yield sse("content_block_start", {
                    "type": "content_block_start",
                    "index": content_index,
                    "content_block": {
                        "type": "tool_use",
                        "id": state.tool_ids.get(tc_idx) or f"toolu_{uuid.uuid4().hex[:24]}",
                        "name": state.tool_names.get(tc_idx, f"tool_{tc_idx}"),
                        "input": {},
                    },
                })
                state.tool_started[tc_idx] = True

            if isinstance(fn_args, str) and fn_args:
                yield sse("content_block_delta", {
                    "type": "content_block_delta",
                    "index": content_index,
                    "delta": {
                        "type": "input_json_delta",
                        "partial_json": fn_args,
                    },
                })

    if state.text_started and not state.text_closed:
        yield sse("content_block_stop", {
            "type": "content_block_stop",
            "index": state.text_index,
        })
        state.text_closed = True

    for tc_idx, started in state.tool_started.items():
        if started:
            yield sse("content_block_stop", {
                "type": "content_block_stop",
                "index": state.tool_indexes[tc_idx],
            })

    yield sse("message_delta", {
        "type": "message_delta",
        "delta": {
            "stop_reason": map_finish_reason(finish_reason_final, saw_tool),
            "stop_sequence": None,
        },
        "usage": {
            "output_tokens": state.output_tokens,
        },
    })

    yield sse("message_stop", {
        "type": "message_stop",
    })


def build_forward_headers(incoming_headers: Dict[str, str], stream: bool) -> Dict[str, str]:
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "text/event-stream" if stream else "application/json",
    }

    passthrough = [
        "anthropic-version",
        "anthropic-beta",
        "x-claude-code-session-id",
        "x-request-id",
    ]
    for key in passthrough:
        val = incoming_headers.get(key)
        if val:
            headers[key] = val

    return headers


@app.get("/")
async def root_get():
    return {"ok": True, "service": "nvidia-claude-proxy"}


@app.head("/")
async def root_head():
    return Response(status_code=200)


@app.get("/health")
async def health_get():
    return {"ok": True}


@app.head("/health")
async def health_head():
    return Response(status_code=200)


@app.get("/v1/models")
async def models():
    model = os.getenv("CURRENT_MODEL") or DEFAULT_MODEL
    return {
        "data": [
            {
                "id": model,
                "type": "model",
                "display_name": model,
            }
        ]
    }


@app.post("/v1/messages/count_tokens")
async def count_tokens(
    request: Request,
    anthropic_version: Optional[str] = Header(default=None),
    anthropic_beta: Optional[str] = Header(default=None),
):
    try:
        body = await request.json()
    except Exception as e:
        return JSONResponse({"error": f"请求体不是合法 JSON: {e}"}, status_code=400)

    messages = body.get("messages", []) or []
    system = body.get("system")
    tools = body.get("tools")
    input_tokens = estimate_tokens_from_messages(messages, system=system, tools=tools)

    log_event(
        "count_tokens",
        anthropic_version=anthropic_version,
        anthropic_beta=anthropic_beta,
        message_count=len(messages),
        has_system=bool(system),
        has_tools=bool(tools),
        estimated_input_tokens=input_tokens,
    )

    return JSONResponse({"input_tokens": input_tokens})


@app.post("/v1/messages")
async def messages(
    request: Request,
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    anthropic_version: Optional[str] = Header(default=None),
    anthropic_beta: Optional[str] = Header(default=None),
    x_claude_code_session_id: Optional[str] = Header(default=None),
):
    if not NVIDIA_API_KEY:
        return JSONResponse({"error": "NVIDIA_API_KEY 未设置"}, status_code=500)

    try:
        body = await request.json()
    except Exception as e:
        return JSONResponse({"error": f"请求体不是合法 JSON: {e}"}, status_code=400)

    model = body.get("model") or os.getenv("CURRENT_MODEL") or DEFAULT_MODEL
    stream = bool(body.get("stream", False))

    log_event(
        "incoming_messages_request",
        path=str(request.url.path),
        query=str(request.url.query),
        model=model,
        stream=stream,
        has_tools=bool(body.get("tools")),
        tool_choice=body.get("tool_choice"),
        has_system=bool(body.get("system")),
        message_count=len(body.get("messages", []) or []),
        anthropic_version=anthropic_version,
        anthropic_beta=anthropic_beta,
        x_claude_code_session_id=x_claude_code_session_id,
    )

    openai_payload = build_openai_request(body)

    log_event(
        "forward_to_nvidia",
        upstream_url=f"{NVIDIA_BASE}/chat/completions",
        model=openai_payload.get("model"),
        stream=openai_payload.get("stream"),
        has_tools=bool(openai_payload.get("tools")),
        tool_choice=openai_payload.get("tool_choice"),
        message_count=len(openai_payload.get("messages", [])),
    )

    headers = build_forward_headers(dict(request.headers), stream=stream)
    url = f"{NVIDIA_BASE}/chat/completions"

    if stream:
        async def gen() -> AsyncGenerator[str, None]:
            timeout = httpx.Timeout(
                connect=CONNECT_TIMEOUT,
                read=READ_TIMEOUT_VALUE,
                write=WRITE_TIMEOUT,
                pool=CONNECT_TIMEOUT,
            )
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream("POST", url, headers=headers, json=openai_payload) as resp:
                    if resp.status_code >= 400:
                        error_text = await resp.aread()
                        err = error_text.decode("utf-8", errors="replace")
                        log_event(
                            "upstream_stream_error",
                            status_code=resp.status_code,
                            model=model,
                            upstream_url=url,
                            error=err,
                        )
                        yield sse("error", {
                            "type": "error",
                            "error": {
                                "message": err,
                                "status_code": resp.status_code,
                                "upstream_url": url,
                                "model": model,
                            },
                        })
                        return

                    async for item in openai_stream_to_anthropic(resp, model):
                        yield item

        return StreamingResponse(
            gen(),
            media_type="text/event-stream; charset=utf-8",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            },
        )

    timeout = httpx.Timeout(DEFAULT_TIMEOUT)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, headers=headers, json=openai_payload)

    if resp.status_code >= 400:
        log_event(
            "upstream_error",
            status_code=resp.status_code,
            model=model,
            upstream_url=url,
            error=resp.text,
        )
        return PlainTextResponse(resp.text, status_code=resp.status_code)

    try:
        data = resp.json()
    except Exception:
        log_event("upstream_invalid_json", model=model, raw=resp.text)
        return PlainTextResponse(resp.text, status_code=500)

    return JSONResponse(openai_json_to_anthropic(data, model))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
