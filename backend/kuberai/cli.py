"""Dev CLI.

    kuberai ping [--role fast|analyst]   # test LiteLLM connectivity
    kuberai chat "what's our runway?"    # run one turn through the agent graph
    kuberai serve                        # start the API
"""

from __future__ import annotations

import argparse
import asyncio

from langchain_core.messages import AIMessage, HumanMessage


async def _ping(role: str) -> None:
    from kuberai.llm import ModelRole, acomplete, resolve_model

    r = ModelRole(role)
    print(f"model: {resolve_model(r)}")
    print("reply:", await acomplete([{"role": "user", "content": "Reply with: pong"}], role=r))


async def _chat(message: str) -> None:
    from kuberai.agents import build_graph

    result = await build_graph().ainvoke({"messages": [HumanMessage(content=message)], "steps": 0})
    for m in result["messages"]:
        if isinstance(m, AIMessage):
            print(f"\n[{m.name}]\n{m.content}")


def main() -> None:
    p = argparse.ArgumentParser(prog="kuberai")
    sub = p.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("ping")
    pp.add_argument("--role", default="fast", choices=["fast", "analyst"])
    pc = sub.add_parser("chat")
    pc.add_argument("message")
    ps = sub.add_parser("serve")
    ps.add_argument("--port", type=int, default=8000)
    a = p.parse_args()

    if a.cmd == "ping":
        asyncio.run(_ping(a.role))
    elif a.cmd == "chat":
        asyncio.run(_chat(a.message))
    elif a.cmd == "serve":
        import uvicorn

        uvicorn.run("kuberai.main:app", port=a.port, reload=True)


if __name__ == "__main__":
    main()
