"""Web chat for the churn retention agent. Run from the project root: streamlit run src/app.py"""
import logging, uuid
import streamlit as st
from main import create_app          # also loads .env and sets up logs/agent.log

EXAMPLES = ["Will customer 7590-VHVEG leave?",
            "Which offers can customer 7590-VHVEG get?",
            "Assess customer 7590-VHVEG and draft a retention message."]

st.set_page_config(page_title="Churn Retention Agent", page_icon="💬")

@st.cache_resource
def load_agent():
    return create_app()

def new_chat():
    st.session_state.thread = str(uuid.uuid4())   # new memory for the agent
    st.session_state.history = []

def show(message):
    with st.chat_message(message["role"]):
        st.markdown(message["text"].replace("$", "\\$"))
        if message["role"] == "assistant" and "iterations" in message:
            title = f"Agent steps: {message['iterations']} of 5 iterations, {len(message['steps'])} tool calls"
            with st.expander(title):
                for n, step in enumerate(message["steps"], 1):
                    ok = "✅" if step["result"].get("ok") else "⚠️"
                    st.markdown(f"{ok} **{n}. {step['tool']}**")
                    st.caption("Input")
                    st.json(step["args"])
                    st.caption("Output")
                    st.json(step["result"], expanded=False)
                if not message["steps"]:
                    st.write("No tool was needed.")

if "thread" not in st.session_state:
    new_chat()

st.title("Customer Churn Retention Agent")
st.caption("Educational project. Offers are fictional and churn scores are estimates.")

with st.sidebar:
    st.button("New conversation", on_click=new_chat, use_container_width=True)
    st.subheader("Try an example")
    clicked = None
    for example in EXAMPLES:
        if st.button(example, use_container_width=True):
            clicked = example

for message in st.session_state.history:
    show(message)

text = st.chat_input("Ask about a customer, an offer or a policy") or clicked
if text and text.strip():
    user = {"role": "user", "text": text.strip()}
    st.session_state.history.append(user)
    show(user)
    try:
        with st.spinner("The agent is working..."):
            logging.getLogger("agent").info("user=%s", user["text"])
            state = load_agent().invoke(
                {"messages": [("user", user["text"])], "iteration": 0, "tool_results": []},
                {"configurable": {"thread_id": st.session_state.thread}})
        reply = {"role": "assistant", "text": state["messages"][-1].text,
                 "iterations": state["iteration"], "steps": state["tool_results"]}
    except Exception as e:
        logging.getLogger("agent").exception("request failed")
        reply = {"role": "assistant",
                 "text": f"Something went wrong ({type(e).__name__}). Start a new conversation and try again."}
    st.session_state.history.append(reply)
    show(reply)
