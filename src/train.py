import joblib, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

df = pd.read_csv("data/telco.csv")
df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce").fillna(0)  # 11 blanks, all tenure 0
X = df.drop(columns=["customerID", "Churn"])
y = (df["Churn"] == "Yes").astype(int)
num = ["SeniorCitizen", "tenure", "MonthlyCharges", "TotalCharges"]
cat = [c for c in X.columns if c not in num]

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
model = Pipeline([
    ("prep", ColumnTransformer([("num", StandardScaler(), num),
                                ("cat", OneHotEncoder(handle_unknown="ignore"), cat)])),
    ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
]).fit(X_tr, y_tr)
print(classification_report(y_te, model.predict(X_te)))
print("ROC-AUC", roc_auc_score(y_te, model.predict_proba(X_te)[:, 1]))
joblib.dump(model, "models/churn.joblib")
