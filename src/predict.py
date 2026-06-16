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


def human_reasons(row: dict) -> list[str]:
    reasons = []
    if row["email_domain"] != "bashkirenergo.ru":
        reasons.append("Внешняя почта (не bashkirenergo.ru)")
    if int(row.get("in_access_table", 0)) == 0:
        reasons.append("Пользователь отсутствует в таблице доступа")
    if int(row.get("has_sz", 0)) == 0 and int(row.get("has_approved_request", 0)) == 0:
        reasons.append("Нет служебной записки и нет одобренной заявки")
    if int(row.get("docs_complete", 0)) == 0:
        reasons.append("Неполные/не заполнены обязательные данные")
    if row.get("position_norm") == "other":
        reasons.append("Необычная/неопределённая должность — лучше доп.проверка")
    if not reasons:
        reasons.append("Формальные признаки в норме")
    return reasons[:4]


def decide_with_thresholds(probs: dict) -> str:
    if probs.get("allow", 0.0) >= 0.90:
        return "allow"
    if probs.get("deny", 0.0) >= 0.70:
        return "deny"
    return "review"


def main():
    root = Path(__file__).resolve().parents[1]
    model_path = root / "models" / "catboost_epgu.cbm"

    model = CatBoostClassifier()
    model.load_model(model_path)

    row = {
        "org_name": 'ООО "БСК"',
        "fio": "Петров Павел Сергеевич",
        "position": "Ведущий инженер",
        "email": "petrovps@bashkirenergo.ru",
        "in_access_table": 1,
        "has_sz": 0,
        "has_approved_request": 1,
        "docs_complete": 1,
    }

    row["email_domain"] = email_domain(row["email"])
    row["position_norm"] = position_norm(row["position"])

    features = [
        "in_access_table",
        "has_sz",
        "has_approved_request",
        "docs_complete",
        "email_domain",
        "position_norm",
    ]

    X = pd.DataFrame([row])[features]
    proba = model.predict_proba(X)[0]
    probs = dict(zip(model.classes_, proba))

    decision = decide_with_thresholds(probs)

    mapping = {"allow": "РАЗРЕШИТЬ", "deny": "ОТКАЗАТЬ", "review": "НУЖНА ДОП.ПРОВЕРКА"}

    print("\n=== Результат ===")
    print(f"Рекомендация: {mapping[decision]}")
    print(f"Уверенность: {probs.get(decision, 0.0):.3f}")
    print("Вероятности:", {k: round(float(v), 3) for k, v in probs.items()})
    print("Причины:")
    for r in human_reasons(row):
        print("-", r)


if __name__ == "__main__":
    main()