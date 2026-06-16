from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REQUESTS_PATH = ROOT / "data" / "requests.csv"

COLUMNS = [
    "request_id","created_at","org_name","fio","position","email",
    "in_access_table","has_sz","has_approved_request","docs_complete","status"
]

def load_requests_table() -> pd.DataFrame:
    if not REQUESTS_PATH.exists():
        return pd.DataFrame(columns=COLUMNS)

    df = pd.read_csv(REQUESTS_PATH)

    # гарантируем колонки
    for c in COLUMNS:
        if c not in df.columns:
            df[c] = "" if c in ["request_id","created_at","org_name","fio","position","email","status"] else 0

    # типы
    for col in ["in_access_table", "has_sz", "has_approved_request", "docs_complete"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    df["status"] = df["status"].fillna("new").astype(str)
    df["request_id"] = df["request_id"].astype(str)

    return df[COLUMNS]

def save_requests_table(df: pd.DataFrame) -> None:
    REQUESTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(REQUESTS_PATH, index=False)

def next_request_id(df: pd.DataFrame) -> str:
    if df.empty:
        return "REQ-0001"
    nums = []
    for x in df["request_id"].astype(str).tolist():
        try:
            nums.append(int(x.split("-")[1]))
        except Exception:
            pass
    n = max(nums) + 1 if nums else (len(df) + 1)
    return f"REQ-{n:04d}"

def add_request(row: dict) -> str:
    df = load_requests_table()
    req_id = next_request_id(df)

    new_row = {
        "request_id": req_id,
        "created_at": row.get("created_at", ""),
        "org_name": row.get("org_name", ""),
        "fio": row.get("fio", ""),
        "position": row.get("position", ""),
        "email": row.get("email", ""),
        "in_access_table": int(row.get("in_access_table", 0)),
        "has_sz": int(row.get("has_sz", 0)),
        "has_approved_request": int(row.get("has_approved_request", 0)),
        "docs_complete": int(row.get("docs_complete", 0)),
        "status": row.get("status", "new"),
    }

    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    save_requests_table(df)
    return req_id

def mark_processed(request_id: str) -> bool:
    df = load_requests_table()
    mask = df["request_id"].astype(str) == str(request_id)
    if not mask.any():
        return False
    df.loc[mask, "status"] = "processed"
    save_requests_table(df)
    return True