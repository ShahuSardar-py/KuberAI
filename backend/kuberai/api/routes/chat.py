import uuid

from fastapi import APIRouter
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from kuberai.api.deps import get_graph

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    thread_id: str | None = None


class AgentReply(BaseModel):
    agent: str
    content: str


class ChatResponse(BaseModel):
    thread_id: str
    replies: list[AgentReply]
    dashboard_ops: list[dict]


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    thread_id = req.thread_id or str(uuid.uuid4())
    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    before = len((await graph.aget_state(config)).values.get("messages", []))

    result = await graph.ainvoke(
        {"messages": [HumanMessage(content=req.message)], "steps": 0},
        config=config,
    )
    new = result["messages"][before + 1 :]  # this turn's agent replies
    return ChatResponse(
        thread_id=thread_id,
        replies=[
            AgentReply(agent=m.name or "assistant", content=str(m.content))
            for m in new
            if isinstance(m, AIMessage)
        ],
        dashboard_ops=result.get("dashboard_ops", []),
    )
