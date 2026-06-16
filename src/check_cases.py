import re
from pathlib import Path

import pandas as pd
from catboost import CatBoostClassifier


def email_domain(email: str) -> str:
    m = re.search(r"@([^@\s]+)$", (email or "").lower())
    if not m:
        return "external"
    dom = m.group(1)
    return "bashkirenergo.ru" if dom == "bashkirenergo.ru" else "external"


def position_norm(pos: str) -> str:
    s = (pos or "").lower()
    if re.search(r"начальн|руковод", s): return "head"
    if re.search(r"ведущ", s): return "lead"
    if re.search(r"инжен", s): return "engineer"
    if re.search(r"техник", s): return "technician"
    return "other"


def decide(row: dict, probs: dict) -> str:
    if row["email_domain"] != "bashkirenergo.ru":
        return "deny"
    if int(row.get("in_access_table", 0)) == 0:
        return "deny"
    if int(row.get("has_sz", 0)) == 0 and int(row.get("has_approved_request", 0)) == 0:
        return "deny"

    if probs.get("allow", 0.0) >= 0.90:
        return "allow"
    if probs.get("deny", 0.0) >= 0.60:
        return "deny"
    return "review"


def predict_one(model: CatBoostClassifier, row: dict) -> tuple[str, dict]:
    row = row.copy()
    row["email_domain"] = email_domain(row.get("email", ""))
    row["position_norm"] = position_norm(row.get("position", ""))

    features = [
        "in_access_table", "has_sz", "has_approved_request", "docs_complete",
        "email_domain", "position_norm"
    ]
    X = pd.DataFrame([row])[features]
    proba = model.predict_proba(X)[0]
    probs = dict(zip(model.classes_, proba))
    return decide(row, probs), probs


def main():
    root = Path(__file__).resolve().parents[1]
    model_path = root / "models" / "catboost_epgu.cbm"

    model = CatBoostClassifier()
    model.load_model(model_path)

    mapping = {"allow": "РАЗРЕШИТЬ", "deny": "ОТКАЗАТЬ", "review": "ДОП.ПРОВЕРКА"}

    cases = [
        ("good_sz", {
            "email": "ivanov_is@bashkirenergo.ru",
            "position": "Инженер",
            "in_access_table": 1,
            "has_sz": 1,
            "has_approved_request": 0,
            "docs_complete": 1
        }, "allow"),

        ("good_req", {
            "email": "petrov_ps@bashkirenergo.ru",
            "position": "Ведущий инженер",
            "in_access_table": 1,
            "has_sz": 0,
            "has_approved_request": 1,
            "docs_complete": 1
        }, "allow"),

        ("external_email", {
            "email": "somebody@gmail.com",
            "position": "Инженер",
            "in_access_table": 1,
            "has_sz": 1,
            "has_approved_request": 0,
            "docs_complete": 1
        }, "deny"),

        ("not_in_table", {
            "email": "user@bashkirenergo.ru",
            "position": "Инженер",
            "in_access_table": 0,
            "has_sz": 1,
            "has_approved_request": 0,
            "docs_complete": 1
        }, "deny"),

        ("no_docs", {
            "email": "user@bashkirenergo.ru",
            "position": "Инженер",
            "in_access_table": 1,
            "has_sz": 0,
            "has_approved_request": 0,
            "docs_complete": 1
        }, "deny"),

        ("incomplete", {
            "email": "user@bashkirenergo.ru",
            "position": "Инженер",
            "in_access_table": 1,
            "has_sz": 1,
            "has_approved_request": 0,
            "docs_complete": 0
        }, "review"),

        ("weird_position", {
            "email": "user@bashkirenergo.ru",
            "position": "Гуру интеграций и магии",
            "in_access_table": 1,
            "has_sz": 1,
            "has_approved_request": 0,
            "docs_complete": 1
        }, "review"),

        ("req_but_incomplete", {
            "email": "user@bashkirenergo.ru",
            "position": "Специалист",
            "in_access_table": 1,
            "has_sz": 0,
            "has_approved_request": 1,
            "docs_complete": 0
        }, "review"),

        ("external_even_if_ok", {
            "email": "user@outlook.com",
            "position": "Начальник отдела",
            "in_access_table": 1,
            "has_sz": 1,
            "has_approved_request": 0,
            "docs_complete": 1
        }, "deny"),

        ("not_in_table_even_if_req", {
            "email": "user@bashkirenergo.ru",
            "position": "Инженер",
            "in_access_table": 0,
            "has_sz": 0,
            "has_approved_request": 1,
            "docs_complete": 1
        }, "deny"),

        ("really_bad", {
            "email": "user@bashkirenergo.ru",
            "position": "Инженер",
            "in_access_table": 1,
            "has_sz": 0,
            "has_approved_request": 0,
            "docs_complete": 0
        }, "deny"),
    ]

    ok = 0
    for name, row, expected in cases:
        pred, probs = predict_one(model, row)
        status = "OK" if pred == expected else "FAIL"
        print(f"{status:4} | {name:20} | ожид={mapping[expected]:12} | факт={mapping[pred]:12} | "
              f"Pallow={probs.get('allow',0):.3f} Pdeny={probs.get('deny',0):.3f} Preview={probs.get('review',0):.3f}")
        if status == "OK":
            ok += 1

    print(f"\nИтог: {ok}/{len(cases)} кейсов совпало с ожиданием.")


if __name__ == "__main__":
    main()