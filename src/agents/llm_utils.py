"""Shared Gemini LLM factory, tool-calling loop, and token/cost tracking."""

import json
import re
import time
from typing import Any, Callable, Dict, List, Tuple, Type, TypeVar

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from src.config import (
    MAX_RETRIES,
    MODEL_NAME,
    REQUEST_TIMEOUT,
    TOKEN_PRICING_PER_1M,
    get_llm_api_key,
)
from src.schemas.tool_outputs import ToolCallRecord

T = TypeVar("T", bound=BaseModel)


def get_chat_model(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    """Create a configured Gemini chat model."""
    kwargs: Dict[str, Any] = {
        "model": MODEL_NAME,
        "google_api_key": get_llm_api_key(required=True),
        "timeout": REQUEST_TIMEOUT,
        "max_retries": MAX_RETRIES,
    }
    if "3.5-flash-lite" not in MODEL_NAME:
        kwargs["temperature"] = temperature
    return ChatGoogleGenerativeAI(**kwargs)


def estimate_cost_usd(input_tokens: int, output_tokens: int, model: str = MODEL_NAME) -> float:
    """Estimate USD cost using configured per-1M token pricing."""
    pricing = TOKEN_PRICING_PER_1M.get(model, {"input": 0.15, "output": 0.60})
    cost = (input_tokens / 1_000_000) * pricing["input"] + (
        output_tokens / 1_000_000
    ) * pricing["output"]
    return round(cost, 6)


def _extract_usage(response: Any) -> Tuple[int, int]:
    """Safely extract (input_tokens, output_tokens) from a LangChain AIMessage."""
    usage = getattr(response, "usage_metadata", None) or {}
    in_tok = int(usage.get("input_tokens", 0) or 0)
    out_tok = int(usage.get("output_tokens", 0) or 0)
    return in_tok, out_tok


def _invoke_with_rate_limit_retry(runnable: Any, messages: List[Any], max_attempts: int = 3) -> Any:
    """Invoke a LangChain runnable and retry transparently on Gemini 429 rate-limit errors."""
    for attempt in range(max_attempts):
        try:
            return runnable.invoke(messages)
        except Exception as exc:
            err_text = str(exc)
            is_rate_limit = "429" in err_text or "RESOURCE_EXHAUSTED" in err_text
            if not is_rate_limit or attempt == max_attempts - 1:
                raise
            match = re.search(r"retry in (\d+(?:\.\d+)?)s", err_text, re.IGNORECASE)
            if not match:
                match = re.search(r"retryDelay['\"]?\s*:\s*['\"](\d+)s", err_text)
            delay = float(match.group(1)) + 1.5 if match else 20.0
            time.sleep(min(max(delay, 5.0), 65.0))
    return runnable.invoke(messages)


def run_tool_agent(
    agent_name: str,
    system_prompt: str,
    user_prompt: str,
    tools: List[Callable],
    output_schema: Type[T],
    max_steps: int = 6,
) -> Tuple[T, List[ToolCallRecord], Dict[str, Any]]:
    """
    Run a Gemini agent with optional read-only tools, log every tool call,
    and parse the final answer into `output_schema`.
    """
    start_time = time.perf_counter()
    llm = get_chat_model(temperature=0.0)
    tool_map = {fn.__name__: fn for fn in tools}
    tool_records: List[ToolCallRecord] = []

    total_in = 0
    total_out = 0

    messages: List[Any] = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    if tools:
        llm_with_tools = llm.bind_tools(tools)
        for _ in range(max_steps):
            ai_msg = _invoke_with_rate_limit_retry(llm_with_tools, messages)
            in_tok, out_tok = _extract_usage(ai_msg)
            total_in += in_tok
            total_out += out_tok
            messages.append(ai_msg)

            tool_calls = getattr(ai_msg, "tool_calls", None) or []
            if not tool_calls:
                break

            for tc in tool_calls:
                name = tc["name"]
                args = tc.get("args", {}) or {}
                call_id = tc.get("id", name)
                fn = tool_map.get(name)

                if fn is None:
                    result = {"error": f"Unknown tool: {name}"}
                    success = False
                    error = result["error"]
                else:
                    try:
                        result = fn(**args)
                        success = True
                        error = None
                    except Exception as exc:
                        result = {"error": str(exc)}
                        success = False
                        error = str(exc)

                tool_records.append(
                    ToolCallRecord(
                        tool_name=name,
                        agent_name=agent_name,
                        arguments=args,
                        output=result if isinstance(result, dict) else {"value": result},
                        success=success,
                        error=error,
                    )
                )
                messages.append(
                    ToolMessage(
                        content=json.dumps(result, default=str),
                        tool_call_id=call_id,
                    )
                )

    # Final structured extraction pass
    structured_llm = llm.with_structured_output(output_schema, include_raw=True)
    messages.append(
        HumanMessage(
            content=(
                "Based ONLY on the conversation and tool outputs above, "
                "return the final structured response."
            )
        )
    )
    raw_result = _invoke_with_rate_limit_retry(structured_llm, messages)
    parsed: T = raw_result["parsed"]
    raw_msg = raw_result.get("raw")
    if raw_msg is not None:
        in_tok, out_tok = _extract_usage(raw_msg)
        total_in += in_tok
        total_out += out_tok

    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    stats = {
        "agent_name": agent_name,
        "latency_ms": latency_ms,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "total_tokens": total_in + total_out,
        "tool_calls_count": len(tool_records),
        "estimated_cost_usd": estimate_cost_usd(total_in, total_out),
    }
    return parsed, tool_records, stats