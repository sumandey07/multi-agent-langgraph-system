import json
import re
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from langchain.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
from typing import TypedDict, Optional
from utilities.llm import create_azure_llm

app = FastAPI(title="planner_agent")

llm = create_azure_llm()

SYSTEM_PROMPT = (
    "You are TRIP_PLANNER agent. Produce JSON ONLY with keys: "
    '"plan_title", "duration_days" (int), "days" (list of day plans), '
    '"budget_estimate" (string)(in inr), "packing_checklist" (list). '
    "Each day plan: {day_number, summary, activities: [{time, activity, notes}] }."
)


class PlannerState(TypedDict):
    user_query: str
    raw_response: Optional[str]


def planner_node(state: PlannerState):
    """LLM invocation wrapped in LangGraph."""
    system = SystemMessage(content=SYSTEM_PROMPT)
    human = HumanMessage(content=state["user_query"])

    ai_msg = llm.invoke([system, human])
    return {"raw_response": ai_msg.content}


workflow = StateGraph(PlannerState)
workflow.add_node("planner", planner_node)
workflow.set_entry_point("planner")
workflow.add_edge("planner", END)

graph = workflow.compile()


@app.get("/")
async def health():
    return {"agent": "trip_planner", "ok": True}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            text = await websocket.receive_text()

            # extract user query from either raw or JSON payload
            try:
                payload = json.loads(text)
                user_query = payload.get("task", "")
            except Exception:
                user_query = text

            # Run LangGraph
            result = graph.invoke({"user_query": user_query})
            raw = (result.get("raw_response") or "").strip()

            parsed = None
            try:

                match = re.search(r"(\{[\s\S]*\})", raw, re.S)
                if match:
                    parsed = json.loads(match.group(1))
                else:
                    parsed = {
                        "plan_title": "Plan",
                        "duration_days": 0,
                        "days": [],
                        "budget_estimate": "",
                        "packing_checklist": [],
                    }
            except Exception:
                parsed = {
                    "plan_title": "Plan",
                    "duration_days": 0,
                    "days": [],
                    "budget_estimate": "",
                    "packing_checklist": [],
                }

            await websocket.send_text(
                json.dumps({"agent": "trip_planner", "payload": parsed})
            )

    except WebSocketDisconnect:
        return

    except Exception as exc:
        try:
            await websocket.send_text(json.dumps({"error": str(exc)}))
        except Exception:
            pass
        await websocket.close()
