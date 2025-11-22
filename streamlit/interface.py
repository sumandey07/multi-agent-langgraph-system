import streamlit as st
import requests
import json
import websocket
import threading
import time
from functools import reduce

ORCHESTRATOR_URL = "http://localhost:8000/query"
LOGS = []

st.set_page_config(page_title="Multi Agent LangGraph System", page_icon="⚡")


def log(msg: str):
    LOGS.append(msg)
    st.session_state.logs = LOGS


def ws_worker(ws_url, payload, output_key):
    try:
        log(f"Connecting to agent WS: {ws_url}")
        ws = websocket.create_connection(ws_url)

        log("Sending payload to agent...")
        ws.send(json.dumps(payload))

        reply = ws.recv()
        log("Received reply from agent.")
        ws.close()

        st.session_state[output_key] = reply

    except Exception as e:
        st.session_state[output_key] = json.dumps({"error": str(e)})
        log(f"Error while communicating over WS: {str(e)}")


st.title("Multi-Agent LangGraph System")
st.caption("Ask anything and the orchestrator will select the correct agent.")

if "history" not in st.session_state:
    st.session_state.history = []

if "logs" not in st.session_state:
    st.session_state.logs = []

for msg in st.session_state.history:
    st.markdown("")
    st.markdown(f"\n**Query:** {msg["question"]}")
    st.markdown("")
    if msg["chosen_agent"] == "weather_agent":
        with st.container():
            st.markdown(f"#### {msg["response"]["city"]}")
            col1, col2, col3 = st.columns(3)
            col1.metric(
                label="Temperature",
                border=True,
                value=msg["response"]["temperature"],
            )
            col2.metric(
                label="Condition",
                border=True,
                value=msg["response"]["condition"],
            )
            col3.metric(
                label="Humidity",
                border=True,
                value=msg["response"]["humidity"],
            )
            st.markdown("")
            st.markdown(f"**Advice:** {msg["response"]["advice"]}")
            st.markdown("")
        st.markdown("")
    elif msg["chosen_agent"] == "movie_recommender":
        res = msg["response"]
        st.markdown(f"#### {res["query_title"]}")
        for movie in res["results"]:
            st.markdown(f"##### {movie["title"]} ({movie["year"]})")
            st.markdown(f"**Director:** {movie["director"]}")
            with st.expander("Cast"):
                for i in movie["cast"]:
                    st.write(i)
            with st.expander("Genres"):
                for i in movie["genres"]:
                    st.write(i)
            st.caption(f"Summary: {movie["summary"]}")
        st.markdown("")
    elif msg["chosen_agent"] == "trip_planner":
        res = msg["response"]
        st.markdown(f"#### {res["plan_title"]}")
        st.markdown(f"**Duration:** {res["duration_days"]} days")
        with st.expander("Travel Itinerary"):
            for day in res["days"]:
                with st.expander(f"Day {day["day_number"]}"):
                    st.markdown(f"##### {day["summary"]}")
                    for activity in day["activities"]:
                        st.markdown(f"**{activity["time"]}**")
                        st.write(f"    {activity["activity"]}")
                        st.caption(f"    {activity["notes"]}")
        with st.expander("Packing Checklist Items"):
            for i in res["packing_checklist"]:
                st.write(i)
        st.markdown(f"**Estimated Cost:** {res["budget_estimate"]}")
    with st.expander("Intermediate Steps"):
        for entry in st.session_state.logs:
            st.text(entry)
        st.markdown("")
    st.divider()

user_query = st.chat_input("Enter your query")

if user_query:
    st.markdown("")
    st.markdown(f"**Query:** {user_query}")
    LOGS.clear()
    st.session_state.logs = []

    # Call Orchestrator
    try:
        with st.spinner("Thinking"):
            msg_box = st.empty()
            log("Sending request to orchestrator...")
            print("Sending request to orchestrator...")
            resp = requests.post(ORCHESTRATOR_URL, params={"req": user_query})
            resp_data = resp.json()
            log(f"Orchestrator response: {json.dumps(resp_data, indent=2)}")
            print("Orchestrator response received")
            chosen_agent = resp_data.get("chosen_agent")
            agent_response = resp_data.get("agent_response")

            # If orchestrator already handled everything (weather/movie)
            if "payload" in agent_response:
                st.success("Final Response")
                st.session_state.history.append(
                    {
                        "question": user_query,
                        "chosen_agent": chosen_agent,
                        "response": agent_response["payload"],
                    }
                )
                if chosen_agent == "weather_agent":
                    res = agent_response["payload"]
                    with st.container():
                        st.markdown(f"#### {res["city"]}")
                        col1, col2, col3 = st.columns(3)
                        col1.metric(
                            label="Temperature",
                            border=True,
                            value=res["temperature"],
                        )
                        col2.metric(
                            label="Condition",
                            border=True,
                            value=res["condition"],
                        )
                        col3.metric(
                            label="Humidity",
                            border=True,
                            value=res["humidity"],
                        )
                        st.markdown("")
                        st.markdown(f"**Advice:** {res["advice"]}")
                elif chosen_agent == "movie_recommender":
                    res = agent_response["payload"]
                    st.markdown(f"#### {res["query_title"]}")
                    for movie in res["results"]:
                        st.markdown(f"##### {movie["title"]} ({movie["year"]})")
                        st.markdown(f"**Director:** {movie["director"]}")
                        with st.expander("Cast"):
                            for i in movie["cast"]:
                                st.write(i)
                        with st.expander("Genres"):
                            for i in movie["genres"]:
                                st.write(i)
                        st.caption(f"Summary: {movie["summary"]}")
                elif chosen_agent == "trip_planner":
                    res = agent_response["payload"]
                    st.markdown(f"#### {res["plan_title"]}")
                    st.markdown(f"**Duration:** {res["duration_days"]} days")
                    with st.expander("Travel Itinerary"):
                        for day in res["days"]:
                            with st.expander(f"Day {day["day_number"]}"):
                                st.markdown(f"##### {day["summary"]}")
                                for activity in day["activities"]:
                                    st.markdown(f"**{activity["time"]}**")
                                    st.write(f"    {activity["activity"]}")
                                    st.caption(f"    {activity["notes"]}")
                    with st.expander("Packing Checklist Items"):
                        for i, s in enumerate(res["packing_checklist"]):
                            st.write(f"{i+1}. {s}")
                    st.markdown(f"**Estimated Cost:** {res["budget_estimate"]}")
            else:
                # For agents requiring WS (trip_planner)
                if chosen_agent == "trip_planner":
                    # trip planner registry output contains WS URL
                    # orchestrator returned: {"ws_url": "..."}
                    ws_url = agent_response.get("ws_url")
                    if not ws_url:
                        st.error("No WS URL returned from orchestrator.")
                    else:
                        payload = {"task": user_query}

                        output_key = "ws_reply"
                        st.session_state[output_key] = None

                        # run websocket in thread
                        thread = threading.Thread(
                            target=ws_worker,
                            args=(ws_url, payload, output_key),
                            daemon=True,
                        )
                        thread.start()

                        # wait for reply
                        with st.spinner("Waiting for agent reply..."):
                            while st.session_state[output_key] is None:
                                time.sleep(0.1)

                        reply = st.session_state[output_key]
                        st.success("Final Response:")
                        try:
                            st.json(json.loads(reply))
                        except:
                            st.text(reply)

            st.markdown("")
            with st.expander("Intermediate Steps"):
                for entry in st.session_state.logs:
                    st.text(entry)
            st.markdown("")

    except Exception as e:
        st.error(f"Failed: {e}")
        log(f"Error: {e}")

        st.markdown("")
        with st.expander("Intermediate Steps"):
            for entry in st.session_state.logs:
                st.text(entry)
        st.markdown("")
