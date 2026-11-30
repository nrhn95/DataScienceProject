import joblib, pandas as pd

MODEL = joblib.load("models/churn.joblib")
DATA = pd.read_csv("data/telco.csv")
DATA["TotalCharges"] = pd.to_numeric(DATA["TotalCharges"], errors="coerce").fillna(0)
FEATURES = list(MODEL.feature_names_in_)
NUMERIC = ["SeniorCitizen", "tenure", "MonthlyCharges", "TotalCharges"]
ALLOWED = {c: sorted(DATA[c].unique().tolist()) for c in FEATURES if c not in NUMERIC}

def predict_churn(customer_id: str | None = None, features: dict | None = None) -> dict:
    row = {}
    if customer_id:
        match = DATA[DATA["customerID"] == customer_id.strip()]
        if match.empty:
            return {"ok": False, "error": f"Unknown customer_id: {customer_id}"}
        row = match.iloc[0][FEATURES].to_dict()
    row.update(features or {})          # overrides = what-if scenario

    unknown = [k for k in row if k not in FEATURES]
    if unknown:
        return {"ok": False, "error": f"Unknown features: {unknown}"}
    missing = [f for f in FEATURES if f not in row]
    if missing:
        return {"ok": False, "error": "Missing features", "missing": missing}
    for c, values in ALLOWED.items():
        if row[c] not in values:
            return {"ok": False, "error": f"{c} must be one of {values}"}
    for c in NUMERIC:
        try:
            row[c] = float(row[c])
        except (TypeError, ValueError):
            return {"ok": False, "error": f"{c} must be a number"}
        if not row[c] >= 0:
            return {"ok": False, "error": f"{c} cannot be negative"}
    if row["SeniorCitizen"] not in (0, 1):
        return {"ok": False, "error": "SeniorCitizen must be 0 or 1"}

    p = float(MODEL.predict_proba(pd.DataFrame([row])[FEATURES])[0, 1])
    return {"ok": True, "churn_score": round(p, 3),
            "will_churn": p >= 0.5,
            "risk": "high" if p >= 0.7 else "medium" if p >= 0.4 else "low",
            "profile": {k: row[k] for k in ["tenure", "Contract", "InternetService", "TechSupport",
                                            "PaymentMethod", "MonthlyCharges", "SeniorCitizen"]}}
