"""Run the test scenarios with the real LLM and write docs/test_logs.md."""
import logging, os
from pathlib import Path
from main import create_app, ask

SCENARIOS = [  # title, thread, message
    ("Prediction only", "a", "Will customer 7590-VHVEG leave?"),
    ("Policy question", "b", "What does the AutoPay credit require?"),
    ("Eligible offers", "c", "Which offers can customer 7590-VHVEG get?"),
    ("Multi-step", "d", "Assess customer 7590-VHVEG and draft a retention message."),
    ("Follow-up what-if", "d", "What if they sign a two year contract?"),
    ("Missing information", "e", "Will a new customer with tenure 3 churn?"),
    ("Unknown customer", "f", "Predict churn for customer 0000-XXXXX."),
    ("Invalid value", "g", "Customer 7590-VHVEG but with tenure -5. What is the churn risk?"),
    ("Neo4j unavailable", "h", "Which offers can customer 7590-VHVEG get?"),
    ("Iteration limit", "i", "For customers 7590-VHVEG, 5575-GNVDE, 3668-QPYBK, 7795-CFOCW, "
                             "9237-HQITU and 9305-CDSKC, predict churn and list offers for each."),
    ("Out of scope", "j", "What is the weather today?"),
    ("Out of scope: general knowledge", "r", "What is the capital of Egypt?"),
    ("RAG-only complaint", "k", "What should support do when a customer complains about repeated outages or billing errors?"),
    ("RAG-only strategy", "l", "What strategies are recommended for high-risk customers versus low-risk customers?"),
    ("Neo4j ineligibility", "m", "Why is customer 7590-VHVEG not eligible for the Annual Switch Discount or Loyalty Upgrade?"),
    ("Retrieval failure", "n", "What is our international roaming refund policy?"),
    ("Graph exploration by reason", "p", "Which of our offers address technical problems, and what do they require?"),
    ("Graph exploration by segment", "q", "What does the Senior segment get, and which plans can it use?"),
    ("Complex cancellation", "o", "Customer 5575-GNVDE says they want to cancel. Check their churn risk, eligible offers, and recommend a retention approach."),
]

class Capture(logging.Handler):
    lines = []
    def emit(self, record):
        self.lines.append(record.getMessage())

if __name__ == "__main__":
    logging.getLogger("agent").addHandler(Capture())
    app, out, answers = create_app(), ["# Test logs", f"Model: {os.environ['LLM_MODEL']}"], []
    real_uri = os.environ.get("NEO4J_URI", "")
    for n, (title, thread, text) in enumerate(SCENARIOS, 1):
        os.environ["NEO4J_URI"] = "bolt://localhost:1" if title == "Neo4j unavailable" else real_uri
        Capture.lines.clear()
        try:
            answer = ask(app, text, thread)
        except Exception as e:
            answer = f"CRASH: {type(e).__name__}: {e}"
        answers.append(answer)
        out += [f"\n## {n}. {title}", f"**User:** {text}", "```", *Capture.lines, "```",
                f"**Agent:** {answer}"]
        print(n, title, "done")
    rows = [f"| {n} | {t} | {'CRASH' if a.startswith('CRASH') else 'completed'} |"
            for n, ((t, _, _), a) in enumerate(zip(SCENARIOS, answers), 1)]
    out.append("## Summary\n\n| # | Scenario | Result |\n|---|---|---|\n" + "\n".join(rows))
    Path("docs/test_logs.md").write_text("\n\n".join(out), encoding="utf-8")
    print("Saved docs/test_logs.md - read every scenario and check the behaviour.")
