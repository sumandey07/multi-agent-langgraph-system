import re
from utilities.llm import create_azure_llm
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from langgraph.graph import StateGraph, END
from typing import TypedDict, Optional
from langchain.messages import SystemMessage, HumanMessage

app = FastAPI(title="movie_agent")

llm = create_azure_llm()


class RecommenderState(TypedDict):
    user_query: str
    raw_response: Optional[str]


SYSTEM_PROMPT = """You are a MOVIE_RECOMMENDER agent. Produce JSON only with the keys: 
    "query_title" (short human-friendly summary), and 
    "results" (up to 4 objects with keys: title, year, director, cast, genres, summary).

    Recommend movies based on genres, date ranges, actors, or directors, combining criteria when needed. 
    If uncertain, set intent="unknown" and provide helpful guidance.
"""


def recommender_node(state: RecommenderState):
    """LLM invocation wrapped in LangGraph."""
    system = SystemMessage(content=SYSTEM_PROMPT)
    human = HumanMessage(content=state["user_query"])

    ai_msg = llm.invoke([system, human])
    return {"raw_response": ai_msg.content}


workflow = StateGraph(RecommenderState)
workflow.add_node("recommender", recommender_node)
workflow.set_entry_point("recommender")
workflow.add_edge("recommender", END)

graph = workflow.compile()


@app.get("/")
async def health():
    return {"agent": "movie_recommender", "ok": True}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            text = await websocket.receive_text()
            try:
                payload = json.loads(text)
                user_query = payload.get("query", "")
            except Exception:
                user_query = text

            # Run LangGraph
            result = graph.invoke({"user_query": user_query})
            raw = (result.get("raw_response") or "").strip()

            # Try extract JSON from model output
            parsed = None
            try:
                # Try to find a JSON object in the response

                m = re.search(r"(\{[\s\S]*\})", raw, re.S)
                if m:
                    parsed = json.loads(m.group(1))
                else:
                    # best-effort fallback
                    parsed = {
                        "query_title": raw[:300],
                        "results": [],
                    }
            except Exception as e:
                parsed = {
                    "query_title": raw[:300],
                    "results": [],
                }

            await websocket.send_text(
                json.dumps({"agent": "movie_recommender", "payload": parsed})
            )
    except WebSocketDisconnect:
        return
    except Exception as exc:
        # If something unexpected, send an error JSON then close
        try:
            await websocket.send_text(json.dumps({"error": str(exc)}))
        except Exception:
            pass
        await websocket.close()
