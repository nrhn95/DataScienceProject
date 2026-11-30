import os, sys
from neo4j import GraphDatabase

OFFERS = [  # id, name, target segment, plans, requirements (field, op, value)
 ("OFF1","Annual Switch Discount","Month-to-month",["DSL","Fiber optic","No"],[("Contract","eq","Month-to-month"),("tenure","gte",3)]),
 ("OFF2","Free Tech Support (6 months)","Unsupported internet user",["DSL","Fiber optic"],[("TechSupport","eq","No")]),
 ("OFF3","AutoPay Credit","Check payer",["DSL","Fiber optic","No"],[("PaymentMethod","in",["Electronic check","Mailed check"])]),
 ("OFF4","Senior Support Plan","Senior",["DSL","Fiber optic","No"],[("SeniorCitizen","eq",1)]),
 ("OFF5","Loyalty Upgrade","Loyal",["DSL","Fiber optic","No"],[("tenure","gte",48)]),
 ("OFF6","New Customer Onboarding","New customer",["DSL","Fiber optic","No"],[("tenure","lte",12)]),
]

def get_driver():
    return GraphDatabase.driver(os.environ["NEO4J_URI"],
                                auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"]))

def seed():
    with get_driver() as d:
        for label, key in [("Offer","id"),("Segment","name"),("Plan","name"),("Requirement","key")]:
            d.execute_query(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{key} IS UNIQUE")
        for oid, name, segment, plans, reqs in OFFERS:
            d.execute_query("""
                MERGE (o:Offer {id:$id}) SET o.name=$name
                MERGE (s:Segment {name:$segment})
                MERGE (o)-[:TARGETS]->(s)
                WITH o, s
                UNWIND $plans AS plan
                MERGE (p:Plan {name:plan})
                MERGE (o)-[:APPLIES_TO]->(p)
                MERGE (s)-[:CAN_USE]->(p)
                """, id=oid, name=name, segment=segment, plans=plans)
            for field, op, value in reqs:
                d.execute_query("""
                    MATCH (o:Offer {id:$id})
                    MERGE (r:Requirement {key:$key}) SET r.field=$field, r.op=$op, r.value=$value
                    MERGE (o)-[:REQUIRES]->(r)
                    """, id=oid, key=f"{field} {op} {value}", field=field, op=op, value=value)
    print("graph seeded")

QUERY = """
MATCH (o:Offer)-[:TARGETS]->(s:Segment)
MATCH (o)-[:APPLIES_TO]->(p:Plan)
OPTIONAL MATCH (o)-[:REQUIRES]->(r:Requirement)
RETURN o.id AS id, o.name AS name, s.name AS segment,
       collect(DISTINCT p.name) AS plans,
       collect(DISTINCT r {.field, .op, .value}) AS requirements
ORDER BY id
"""

def meets(actual, op, value):
    if op == "eq":  return actual == value
    if op == "gte": return actual >= value
    if op == "lte": return actual <= value
    return actual in value

def find_offers(profile: dict) -> dict:
    needed = ["Contract","tenure","InternetService","TechSupport","PaymentMethod","SeniorCitizen"]
    missing = [f for f in needed if profile.get(f) is None]
    if missing:
        return {"ok": False, "error": "Missing information", "missing": missing}
    with get_driver() as d:
        records = d.execute_query(QUERY).records
    if not records:
        return {"ok": False, "error": "Graph is empty. Run: python src/graph_tool.py"}
    eligible, not_eligible = [], []
    for rec in records:
        failed = [f"{r['field']} {r['op']} {r['value']}" for r in rec["requirements"]
                  if not meets(profile[r["field"]], r["op"], r["value"])]
        if profile["InternetService"] not in rec["plans"]:
            failed.append(f"plan must be one of {rec['plans']}")
        item = {"offer_id": rec["id"], "name": rec["name"], "segment": rec["segment"]}
        if failed: not_eligible.append(item | {"failed": failed})
        else: eligible.append(item)
    return {"ok": True, "eligible": eligible, "not_eligible": not_eligible, "source": "Neo4j"}

if __name__ == "__main__":
    from dotenv import load_dotenv; load_dotenv()
    seed()
