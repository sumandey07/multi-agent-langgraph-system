import json
import re
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from langchain.messages import SystemMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, END
from typing import TypedDict, Optional
from utilities.llm import create_azure_llm
from .tools import get_weather_data

app = FastAPI(title="weather_agent")

base_llm = create_azure_llm()

# LLM bound with tools
llm = base_llm.bind_tools([get_weather_data])


SYSTEM_PROMPT = """
You are WEATHER_AGENT.
You MUST call the tool get_weather_data(city=...) before responding.
Always strictly call the tool first to fetch weather. Do not invent or assume data.
After receiving tool output, return JSON ONLY with:
{
  "city": str,
  "temperature": str,
  "condition": str,
  "humidity": str,
  "advice": str
}
"""


class WeatherState(TypedDict):
    user_query: str
    messages: list
    raw_response: Optional[str]


def llm_node(state: WeatherState):
    response = llm.invoke(state["messages"])
    return {"messages": state["messages"] + [response]}


def tool_node(state: WeatherState):
    last = state["messages"][-1]

    if not hasattr(last, "tool_calls") or not last.tool_calls:
        return state  # no tool call → nothing to do

    tc = last.tool_calls[0]
    if tc["name"] == "get_weather_data":
        city = tc["args"].get("city")
        result = get_weather_data.run(city)

        tool_msg = ToolMessage(
            content=json.dumps(result),
            tool_call_id=tc["id"],
        )

        return {"messages": state["messages"] + [tool_msg]}

    return state


def final_llm_node(state: WeatherState):
    """Convert tool result to final JSON without hallucinations."""
    response = base_llm.invoke(state["messages"])
    return {"raw_response": response.content}


workflow = StateGraph(WeatherState)

workflow.add_node("llm", llm_node)
workflow.add_node("tool", tool_node)
workflow.add_node("final_llm", final_llm_node)

workflow.set_entry_point("llm")

workflow.add_edge("llm", "tool")
workflow.add_edge("tool", "final_llm")
workflow.add_edge("final_llm", END)

graph = workflow.compile()


@app.get("/")
async def health():
    return {"agent": "weather_agent", "ok": True}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            text = await websocket.receive_text()

            # parse user query
            try:
                payload = json.loads(text)
                user_query = payload.get("place", "")
            except Exception:
                user_query = text

            # initial message list
            msgs = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=user_query),
            ]

            # Run LangGraph
            result = graph.invoke({"user_query": user_query, "messages": msgs})
            raw = (result.get("raw_response") or "").strip()

            # clean JSON
            try:

                match = re.search(r"(\{[\s\S]*\})", raw, re.S)
                parsed = (
                    json.loads(match.group(1))
                    if match
                    else {
                        "city": "",
                        "temperature": "Not Available",
                        "condition": "Unknown",
                        "humidity": "Not Available",
                        "advice": "",
                    }
                )
            except Exception:
                parsed = {
                    "city": "",
                    "temperature": "Not Available",
                    "condition": "Unknown",
                    "humidity": "Not Available",
                    "advice": "",
                }

            await websocket.send_text(
                json.dumps({"agent": "weather_agent", "payload": parsed})
            )

    except WebSocketDisconnect:
        return

    except Exception as exc:
        try:
            await websocket.send_text(json.dumps({"error": str(exc)}))
        except:
            pass
        await websocket.close()
