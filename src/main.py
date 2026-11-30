import logging, os, sys, uuid
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)                      # all paths are relative to the project root
load_dotenv(ROOT / ".env")
Path("logs").mkdir(exist_ok=True)
logging.basicConfig(filename="logs/agent.log", level=logging.WARNING,
                    format="%(asctime)s %(message)s", encoding="utf-8")
logging.getLogger("agent").setLevel(logging.INFO)

from langchain.chat_models import init_chat_model
from agent import build_agent
from tools import TOOLS

def create_app():
    if not os.environ.get("LLM_MODEL"):
        sys.exit("LLM_MODEL is not set. Fill in the .env file (see .env.example).")
    return build_agent(init_chat_model(os.environ["LLM_MODEL"], temperature=0), TOOLS)

def ask(app, text, thread_id):
    logging.getLogger("agent").info("user=%s", text)
    # iteration and tool_results reset for every request; messages are remembered
    state = app.invoke({"messages": [("user", text)], "iteration": 0, "tool_results": []},
                       {"configurable": {"thread_id": thread_id}})
    return state["messages"][-1].text

if __name__ == "__main__":
    app, thread = create_app(), str(uuid.uuid4())
    print("Churn retention agent. Type 'exit' to quit.")
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in {"exit", "quit"}:
            break
        if not text:
            continue
        try:
            print("\nAgent:", ask(app, text, thread))
        except Exception as e:
            logging.getLogger("agent").exception("request failed")
            print(f"\nAgent: Something went wrong ({type(e).__name__}: {e}). Please try again.")
            thread = str(uuid.uuid4())
