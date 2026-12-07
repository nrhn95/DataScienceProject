import json, logging
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

MAX_ITERATIONS = 5
log = logging.getLogger("agent")

SYSTEM = """You are a customer-retention support assistant.
- Scope: you only help with customer churn, retention offers, eligibility and retention policies. Greetings and questions about what you can do are fine. For any other request (general knowledge, geography, weather, news, maths, coding), do not answer it and do not call tools: say in one or two sentences that it is outside what you can help with and list what you can do.
- Use tools for every fact: churn scores, offers, eligibility, policy text. Never invent values or sources.
- Choose only the tools the request needs. Stop as soon as you can answer.
- You may call multiple tools in the same turn when they are independent (e.g., predict_churn and find_offers for the same customer).
- If required information is missing, ask the user for it instead of guessing. Never present assumed or default values as user-supplied facts.
- Never claim a tool was executed when it was not. If a tool fails, clearly report the failure.
- Cite only documents returned by search_policies for the current request. If you did not search, list no sources. If the retrieved passages do not answer the question, state that the available documents do not provide sufficient information.
- When explaining why an offer is eligible or not eligible, use the exact requirements and failed conditions returned by find_offers.
- churn_score is a score, not a probability: never present it as a percentage.
- Before drafting a message about an offer, call search_policies for that offer. State its eligibility and terms as written; add no other conditions. Put at most two offers in a customer message, keep file names and offer IDs out of it (list sources after it), and add no currency or details not in the passages.
- For general questions about offers with no customer (which offer addresses a reason for leaving, what a segment gets, what an offer requires), call find_offers with offer_name, segment or reason instead of asking for customer details.
- When asked which offers a customer can get, list every eligible offer. The two-offer limit applies only to customer messages.
- Predictions are estimates, not certainties."""

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    iteration: int
    tool_results: list

def summarize(results):
    """Readable report built from tool results, used if the model gives no usable answer."""
    lines = []
    for r in results:
        out, args = r["result"], r["args"]
        who = args.get("customer_id") or args.get("query") or "the given details"
        if not out.get("ok"):
            lines.append(f"- {r['tool']} for {who}: failed ({out.get('error')})")
        elif "churn_score" in out:
            lines.append(f"- {who}: {out['risk']} churn risk (score {out['churn_score']}, an estimate)")
        elif "eligible" in out:
            names = ", ".join(o["name"] for o in out["eligible"]) or "none"
            lines.append(f"- {who}: eligible offers: {names}")
        else:
            sources = ", ".join(sorted({p["source"] for p in out.get("passages", [])}))
            lines.append(f"- searched '{who}': found passages in {sources}")
    return "\n".join(lines) or "- nothing yet"

def build_agent(llm, tools):
    by_name = {t.name: t for t in tools}
    llm_with_tools = llm.bind_tools(tools)

    def agent_node(state):
        i = state["iteration"] + 1
        system = SYSTEM
        if i >= MAX_ITERATIONS:
            system += ("\nThis is the last iteration. Do not call tools. State what you found "
                       "and what is still unresolved. If nothing the user asked for is missing, say nothing is unresolved. find_offers has already checked eligibility.")
            model = llm                 # no tools bound: it has to answer
            # Send the results as plain text. With tool-call history and no tools,
            # Gemini returned empty replies.
            requests = [m.text for m in state["messages"] if m.type == "human"]
            prompt = [HumanMessage(
                f"Earlier requests: {requests[:-1]}\nCurrent request: {requests[-1]}\n"
                f"Tool results (JSON): {json.dumps(state['tool_results'])}\n"
                "Answer the current request using only these results.")]
        else:
            model = llm_with_tools
            prompt = state["messages"]
        def usable(r):
            return bool(getattr(r, "tool_calls", None)) and i < MAX_ITERATIONS \
                or not getattr(r, "tool_calls", None) and len(r.text.split()) >= 3

        try:
            reply = model.invoke([SystemMessage(system)] + prompt)
            if not usable(reply):                       # e.g. a one-word reply: retry once
                log.info("iteration=%d unusable reply, retrying: %r", i, reply.text)
                reply = model.invoke([SystemMessage(system + "\nReply in full sentences.")]
                                     + prompt)
            if not usable(reply):
                reply = AIMessage("I could not complete a full answer. Found so far:\n"
                                  f"{summarize(state['tool_results'])}\n"
                                  "Anything else you asked for is still unresolved.")
        except Exception as e:
            log.exception("LLM call failed")
            reply = AIMessage(f"The language model is unavailable ({type(e).__name__}). "
                              f"Found so far:\n{summarize(state['tool_results'])}")
        calls = getattr(reply, "tool_calls", [])
        if calls:
            action_str = ", ".join(c["name"] for c in calls)
            input_str = json.dumps(calls[0]["args"]) if len(calls) == 1 else json.dumps([c["args"] for c in calls])
        else:
            action_str, input_str = "final_answer_or_question", "-"
        log.info("iteration=%d action=%s input=%s", i, action_str, input_str)
        if not calls:
            log.info("iteration=%d output=%s", i, reply.text)
        return {"messages": [reply], "iteration": i}

    def tool_node(state):
        messages, results = [], list(state["tool_results"])
        for call in state["messages"][-1].tool_calls:
            if call["name"] not in by_name:
                out = {"ok": False, "error": f"Unknown tool {call['name']}"}
            else:
                try:
                    out = by_name[call["name"]].invoke(call["args"])
                except Exception as e:
                    out = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            log.info("iteration=%d tool=%s output=%s", state["iteration"], call["name"], json.dumps(out))
            results.append({"tool": call["name"], "args": call["args"], "result": out})
            messages.append(ToolMessage(json.dumps(out), tool_call_id=call["id"], name=call["name"]))
        return {"messages": messages, "tool_results": results}

    def route(state):
        last = state["messages"][-1]
        if getattr(last, "tool_calls", None) and state["iteration"] < MAX_ITERATIONS:
            return "tools"
        return END

    g = StateGraph(AgentState)
    g.add_node("agent", agent_node)
    g.add_node("tools", tool_node)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route, ["tools", END])
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=InMemorySaver())