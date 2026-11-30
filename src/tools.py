from typing import Literal, Optional
from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict

import ml_tool, graph_tool

YN = Optional[Literal["Yes", "No"]]
Addon = Optional[Literal["Yes", "No", "No internet service"]]

class Features(BaseModel):
    """Customer attributes. Fill only values the user actually gave."""
    model_config = ConfigDict(extra="forbid")
    gender: Optional[Literal["Female", "Male"]] = None
    SeniorCitizen: Optional[int] = None
    Partner: YN = None
    Dependents: YN = None
    tenure: Optional[int] = None
    PhoneService: YN = None
    MultipleLines: Optional[Literal["Yes", "No", "No phone service"]] = None
    InternetService: Optional[Literal["DSL", "Fiber optic", "No"]] = None
    OnlineSecurity: Addon = None
    OnlineBackup: Addon = None
    DeviceProtection: Addon = None
    TechSupport: Addon = None
    StreamingTV: Addon = None
    StreamingMovies: Addon = None
    Contract: Optional[Literal["Month-to-month", "One year", "Two year"]] = None
    PaperlessBilling: YN = None
    PaymentMethod: Optional[Literal["Electronic check", "Mailed check",
        "Bank transfer (automatic)", "Credit card (automatic)"]] = None
    MonthlyCharges: Optional[float] = None
    TotalCharges: Optional[float] = None

def _dict(f):
    return f.model_dump(exclude_none=True) if f else {}

@tool
def predict_churn(customer_id: Optional[str] = None, features: Optional[Features] = None) -> dict:
    """Estimate whether a customer will leave. Give customer_id for an existing customer,
    or all attributes in features for a new one. With both, features override the stored
    values (what-if scenario)."""
    return ml_tool.predict_churn(customer_id, _dict(features))

@tool
def find_offers(customer_id: Optional[str] = None, features: Optional[Features] = None) -> dict:
    """Query the knowledge graph for offers, segments and eligibility for a customer.
    Without a customer_id, features needs Contract, tenure, InternetService, TechSupport,
    PaymentMethod and SeniorCitizen."""
    profile = {}
    if customer_id:
        match = ml_tool.DATA[ml_tool.DATA["customerID"] == customer_id.strip()]
        if match.empty:
            return {"ok": False, "error": f"Unknown customer_id: {customer_id}"}
        profile = match.iloc[0][ml_tool.FEATURES].to_dict()
    return graph_tool.find_offers(profile | _dict(features))

@tool
def search_policies(query: str) -> dict:
    """Semantic search over retention policies, service guidelines and offer descriptions.
    Use for terms, conditions and wording. Returns passages with their source file."""
    import rag
    return rag.search_policies(query)

TOOLS = [predict_churn, search_policies, find_offers]
