import asyncio
import json
import os
from typing import Any

import httpx
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")


def check_env() -> None:
    missing = []

    if not OPENROUTER_API_KEY:
        missing.append("OPENROUTER_API_KEY")

    if not MCP_SERVER_URL:
        missing.append("MCP_SERVER_URL")

    if missing:
        raise RuntimeError(
            "Missing environment variables in .env file: " + ", ".join(missing)
        )


def convert_mcp_tools_to_llm_tools(mcp_tools: list[Any]) -> list[dict[str, Any]]:
    """
    Convert MCP tools into OpenAI/OpenRouter tool-call format.
    """
    llm_tools = []

    for tool in mcp_tools:
        llm_tools.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.inputSchema
                    if tool.inputSchema
                    else {
                        "type": "object",
                        "properties": {},
                    },
                },
            }
        )

    return llm_tools


async def call_llm(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Call OpenRouter using OpenAI-compatible chat completions.
    """
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost",
                "X-Title": "SAP CPI MCP Agent",
            },
            json={
                "model": OPENROUTER_MODEL,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
                "temperature": 0.2,
            },
        )

        if response.status_code >= 400:
            raise RuntimeError(
                f"LLM request failed. Status: {response.status_code}. "
                f"Response: {response.text}"
            )

        return response.json()


def mcp_result_to_text(result: Any) -> str:
    """
    Convert MCP tool result into text for the LLM.
    """
    try:
        if hasattr(result, "content"):
            content_items = result.content
            parts = []

            for item in content_items:
                if hasattr(item, "text"):
                    parts.append(item.text)
                else:
                    parts.append(str(item))

            return "\n".join(parts)

        return json.dumps(result, default=str, indent=2)

    except Exception:
        return str(result)


async def run_agent(user_question: str) -> str:
    """
    Connect to MCP server, expose tools to the LLM,
    let the LLM call tools, then return final answer.
    """
    check_env()

    async with streamablehttp_client(MCP_SERVER_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tool_list_response = await session.list_tools()
            mcp_tools = tool_list_response.tools
            llm_tools = convert_mcp_tools_to_llm_tools(mcp_tools)

            messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": (
                        "You are an SAP CPI troubleshooting AI agent. "
                        "Use the available MCP tools to inspect SAP CPI artifacts, "
                        "message processing logs, failed messages, and metadata. "
                        "Do not invent CPI data. If a tool fails, explain the error clearly. "
                        "When summarizing logs, include message GUIDs, timestamps, status, "
                        "integration flow names if available, and recommended next actions."
                    ),
                },
                {
                    "role": "user",
                    "content": user_question,
                },
            ]

            max_steps = 6

            for _ in range(max_steps):
                llm_response = await call_llm(messages, llm_tools)
                assistant_message = llm_response["choices"][0]["message"]

                messages.append(assistant_message)

                tool_calls = assistant_message.get("tool_calls", [])

                if not tool_calls:
                    return assistant_message.get("content", "")

                for tool_call in tool_calls:
                    tool_name = tool_call["function"]["name"]

                    raw_arguments = tool_call["function"].get("arguments") or "{}"

                    try:
                        tool_arguments = json.loads(raw_arguments)
                    except json.JSONDecodeError:
                        tool_arguments = {}

                    print(f"\nCalling MCP tool: {tool_name}")
                    print(f"Arguments: {json.dumps(tool_arguments, indent=2)}")

                    tool_result = await session.call_tool(
                        tool_name,
                        arguments=tool_arguments,
                    )

                    tool_result_text = mcp_result_to_text(tool_result)

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call["id"],
                            "name": tool_name,
                            "content": tool_result_text,
                        }
                    )

            return (
                "The agent reached the maximum number of tool-calling steps. "
                "Try asking a narrower question."
            )


async def main() -> None:
    print("SAP CPI AI Agent")
    print("Connected MCP server:", MCP_SERVER_URL)
    print("Model:", OPENROUTER_MODEL)
    print()

    while True:
        question = input("Ask CPI agent > ").strip()

        if question.lower() in {"exit", "quit", "q"}:
            print("Goodbye.")
            break

        if not question:
            continue

        try:
            answer = await run_agent(question)
            print("\nAgent answer:")
            print(answer)
            print()

        except Exception as exc:
            print("\nError:")
            print(str(exc))
            print()


if __name__ == "__main__":
    asyncio.run(main())