import re
from pathlib import Path

import pandas as pd
import streamlit as st

from catboost import CatBoostClassifier
from streamlit_autorefresh import st_autorefresh

from common import load_requests_table, mark_processed

from datetime import datetime

def greeting_by_time() -> str:
    h = datetime.now().hour
    if 5 <= h < 12:
        return "Доброе утро!"
    if 12 <= h < 18:
        return "Добрый день!"
    return "Добрый вечер!"

def invite_email_text() -> str:
    return (
        f"{greeting_by_time()}\n\n"
        "На вашу почту было отправлено приглашение от no-reply@gosuslugi.ru. "
        "Для принятия приглашения необходимо открыть сообщение в своей электронной почте, "
        "нажать на соответствующую кнопку и пройти авторизацию на портале Госуслуг."
    )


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
    return reasons[:6]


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


@st.cache_resource
def load_model():
    root = Path(__file__).resolve().parents[1]
    model_path = root / "models" / "catboost_epgu.cbm"
    model = CatBoostClassifier()
    model.load_model(model_path)
    return model

@st.cache_data(ttl=2)
def load_requests_table():
    root = Path(__file__).resolve().parents[1]
    path = root / "data" / "requests.csv"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    return df

REQUESTS_PATH = Path(__file__).resolve().parents[1] / "data" / "requests.csv"

@st.cache_data(ttl=2)
def load_requests_table():
    if not REQUESTS_PATH.exists():
        return pd.DataFrame()
    df = pd.read_csv(REQUESTS_PATH)

    for col in ["in_access_table", "has_sz", "has_approved_request", "docs_complete"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    if "status" not in df.columns:
        df["status"] = "new"
    if "request_id" not in df.columns:
        df["request_id"] = [f"REQ-{i+1:04d}" for i in range(len(df))]
    if "created_at" not in df.columns:
        df["created_at"] = ""

    return df


def save_requests_table(df: pd.DataFrame):
    REQUESTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(REQUESTS_PATH, index=False)


def mark_processed(request_id: str):
    df = load_requests_table().copy()
    mask = df["request_id"].astype(str) == str(request_id)
    if mask.any():
        df.loc[mask, "status"] = "processed"
        save_requests_table(df)
        load_requests_table.clear()




def main():
    st.set_page_config(page_title="EGPU Access AI by Timur Baikov", layout="centered")
    st.title("EGPU Access AI")
    st.caption("Рекомендация для сотрудника инфобеза")

    live = st.toggle("Live режим (автообновление)", value=True)

    if live:
        st_autorefresh(interval=3000, key="global_autorefresh")

    model = load_model()
    df = load_requests_table()

    if df.empty:
        st.warning("Нет заявок. Добавь их скриптом:")
        st.code("python src/push_request.py")
        return

    new_ids = df[df["status"].astype(str) == "new"]["request_id"].astype(str).tolist()
    last_seen = st.session_state.get("last_seen_new_ids", set())

    current_set = set(new_ids)
    appeared = current_set - set(last_seen)

    if appeared:
        newest = sorted(list(appeared))[-1]
        st.toast(f"Новая заявка: {newest}", icon="📩")

    st.session_state["last_seen_new_ids"] = current_set

    tab_new, tab_processed = st.tabs(["📥 Новые", "✅ Обработанные"])

    with tab_new:
        st.subheader("Новые заявки")

        view = df[df["status"].astype(str) == "new"].copy()
        view = view.sort_values("created_at", ascending=False)

        if view.empty:
            st.info("Новых заявок нет.")
        else:
            st.dataframe(
                view[[
                    "request_id", "created_at", "org_name", "fio", "position", "email",
                    "in_access_table", "has_sz", "has_approved_request", "docs_complete", "status"
                ]],
                use_container_width=True
            )

            selected = st.selectbox("Выбери заявку", view["request_id"].astype(str).tolist())

            row_df = view[view["request_id"].astype(str) == str(selected)].iloc[0].to_dict()

            col1, col2 = st.columns([1, 1])
            with col1:
                do_reco = st.button("Получить рекомендацию", use_container_width=True)
            with col2:
                do_done = st.button("Отметить обработанной", use_container_width=True)

            if do_done:
                mark_processed(selected)
                st.success(f"Заявка {selected} отмечена как обработанная")
                st.rerun()


            if do_reco:
                row = {
                    "org_name": row_df.get("org_name", ""),
                    "fio": row_df.get("fio", ""),
                    "position": row_df.get("position", ""),
                    "email": row_df.get("email", ""),
                    "in_access_table": int(row_df.get("in_access_table", 0)),
                    "has_sz": int(row_df.get("has_sz", 0)),
                    "has_approved_request": int(row_df.get("has_approved_request", 0)),
                    "docs_complete": int(row_df.get("docs_complete", 0)),
                }
                row["email_domain"] = email_domain(row["email"])
                row["position_norm"] = position_norm(row["position"])

                features = [
                    "in_access_table", "has_sz", "has_approved_request", "docs_complete",
                    "email_domain", "position_norm"
                ]
                X = pd.DataFrame([row])[features]
                proba = model.predict_proba(X)[0]
                probs = dict(zip(model.classes_, proba))

                decision = decide(row, probs)

                mapping = {"allow": "✅ РАЗРЕШИТЬ", "deny": "⛔ ОТКАЗАТЬ", "review": "⚠️ НУЖНА ДОП.ПРОВЕРКА"}
                st.subheader(mapping[decision])
                st.write(f"**Уверенность:** {probs.get(decision, 0.0):.3f}")
                st.write("**Вероятности:**", {k: round(float(v), 3) for k, v in probs.items()})

                st.markdown("### Причины")
                for r in human_reasons(row):
                    st.write(f"- {r}")

                if decision == "allow":
                    st.divider()
                    st.subheader("Сообщение пользователю")
                    st.code(invite_email_text(), language="text")

                st.markdown("### Что запросить/проверить (подсказка)")
                tips = []
                if row["email_domain"] != "bashkirenergo.ru":
                    tips.append("Указать корпоративную почту @bashkirenergo.ru")
                if row["in_access_table"] == 0:
                    tips.append("Добавить пользователя в таблицу доступа")
                if row["has_sz"] == 0 and row["has_approved_request"] == 0:
                    tips.append("Приложить служебную записку или одобренную заявку")
                if row["docs_complete"] == 0:
                    tips.append("Дозаполнить обязательные поля/проверить корректность оформления")
                if not tips:
                    tips.append("Дополнительных действий не требуется")
                for t in tips:
                    st.write(f"- {t}")



    with tab_processed:
        st.subheader("Обработанные заявки")

        done = df[df["status"].astype(str) == "processed"].copy()
        done = done.sort_values("created_at", ascending=False)

        if done.empty:
            st.info("Обработанных заявок пока нет.")
        else:
            st.dataframe(
                done[[
                    "request_id", "created_at", "org_name", "fio", "position", "email",
                    "in_access_table", "has_sz", "has_approved_request", "docs_complete", "status"
                ]],
                use_container_width=True
            )


if __name__ == "__main__":
    main()