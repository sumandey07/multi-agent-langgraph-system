import os
import json
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from utilities.llm import create_azure_llm
from langchain.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
import websocket

load_dotenv()

app = FastAPI(title="orchestrator")

REG_PATH = os.getenv("AGENT_REGISTRY_PATH")
with open(REG_PATH, "r") as f:
    AGENT_REGISTRY = json.load(f)

llm = create_azure_llm()


class OrchestratorState(dict):
    """Holds request, chosen agent, and agent result."""

    user_input: str
    chosen_agent: str
    agent_response: dict


def decide_agent_node(state: OrchestratorState):
    user_input = state["user_input"]

    try:
        system = SystemMessage(
            content=(
                "You are a deterministic router. Choose exactly one agent id from:\n"
                f"{list(AGENT_REGISTRY.keys())}\n\n"
                "Return only the agent id (no punctuation, no explanation).\n"
            )
        )

        human = HumanMessage(content=user_input)
        ai_msg = llm.invoke([system, human])
        raw_output = ai_msg.content.strip()
        print(f"Router LLM output: {raw_output}")

        chosen = None
        raw_lower = raw_output.lower()

        # direct match
        for agent_id in AGENT_REGISTRY.keys():
            if agent_id in raw_lower:
                chosen = agent_id
                break

        # fallback logic (copied exactly from your code)  1
        if not chosen:
            lower = user_input.lower()

            if any(
                k in lower
                for k in [
                    "plan",
                    "travel",
                    "trip",
                    "vacation",
                    "excusrion",
                    "tour",
                    "book",
                    "booking",
                    "attraction",
                    "museum",
                ]
            ):
                chosen = "trip_planner"

            elif any(
                k in lower
                for k in [
                    "directed",
                    "produced",
                    "comedy",
                    "movie",
                    "recommend",
                    "recommended",
                    "movies",
                    "dark comedy",
                    "adventure",
                    "sci-fi",
                    "television",
                    "tv",
                    "entertain",
                    "entertaining",
                    "action",
                    "horror",
                    "cast",
                    "crew",
                    "serial killer",
                    "time travel",
                    "autobiography",
                    "biography",
                    "survival",
                    "drama",
                    "documentary",
                    "anime",
                    "film noir",
                    "slasher",
                    "genre",
                    "suggest",
                    "released",
                    "acted by",
                    "protagonist",
                    "oscar winning",
                ]
            ):
                chosen = "movie_recommender"

            else:
                chosen = "weather_agent"

        print(f"Chosen agent: {chosen}")
        state["chosen_agent"] = chosen
        return state

    except Exception as e:
        print(f"decide_agent error: {e}")
        state["chosen_agent"] = None
        return state


def goto_agent_node(state: OrchestratorState):
    chosen = state["chosen_agent"]
    user_input = state["user_input"]

    if not chosen:
        state["agent_response"] = {"error": "No agent chosen"}
        return state

    entry = AGENT_REGISTRY.get(chosen)
    if not entry:
        state["agent_response"] = {"error": f"Agent {chosen} not in registry"}
        return state

    ws_url = entry["ws_url"]

    # Prepare payload (same as your original logic)  2
    if chosen == "movie_recommender":
        payload = {"query": user_input}
    elif chosen == "trip_planner":
        payload = {"task": user_input}
    else:
        payload = {"place": user_input}

    print(f"Connecting to {ws_url} with payload: {payload}")

    try:
        ws = websocket.create_connection(ws_url)
        ws.send(json.dumps(payload))
        reply = ws.recv()
        ws.close()
        print(f"Agent reply: {reply}")

        try:
            state["agent_response"] = json.loads(reply)
        except:
            state["agent_response"] = {"raw": reply}

    except Exception as e:
        print(f"goto_agent error: {e}")
        state["agent_response"] = {"error": f"Failed to connect to agent: {str(e)}"}

    return state


workflow = StateGraph(OrchestratorState)

workflow.add_node("decide_agent", decide_agent_node)
workflow.add_node("goto_agent", goto_agent_node)

workflow.set_entry_point("decide_agent")
workflow.add_edge("decide_agent", "goto_agent")
workflow.add_edge("goto_agent", END)

orchestrator_graph = workflow.compile()


@app.post("/query")
async def query(req: str):
    try:
        initial_state = {"user_input": req}
        final_state = orchestrator_graph.invoke(initial_state)

        return {
            "ok": True,
            "chosen_agent": final_state["chosen_agent"],
            "agent_response": final_state["agent_response"],
        }

    except Exception as e:
        print("Execution error:", e)
        raise HTTPException(status_code=500, detail=str(e))
