import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2]))

from datetime import datetime
import streamlit as st

from common import add_request


def main():
    st.set_page_config(page_title="Manual Input", layout="centered")
    st.title("➕ Ручной ввод заявки")
    st.caption("Заявка добавляется в data/requests.csv и появляется в очереди на проверку.")

    with st.form("manual_form"):
        org_name = st.selectbox(
            "Организация",
            ['ООО "Башкирэнерго"', 'ООО "БСК"', 'ООО "БЭСК Инжиниринг"', 'АО "БЭСК"'],
        )
        fio = st.text_input("ФИО", placeholder="Иванов Иван Иванович")
        position = st.text_input("Должность", placeholder="Инженер")
        email = st.text_input("Email", placeholder="ivanov_ii@bashkirenergo.ru")

        col1, col2, col3 = st.columns(3)
        with col1:
            in_access_table = st.checkbox("Есть в таблице доступа", value=True)
        with col2:
            has_sz = st.checkbox("Есть служебная записка", value=False)
        with col3:
            has_req = st.checkbox("Есть одобренная заявка", value=True)

        docs_complete = st.checkbox("Данные/документы заполнены корректно", value=True)

        submitted = st.form_submit_button("Отправить на проверку")

    if not submitted:
        return

    if not fio.strip() or not email.strip():
        st.error("Заполни минимум: ФИО и Email.")
        return

    row = {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "org_name": org_name,
        "fio": fio.strip(),
        "position": position.strip(),
        "email": email.strip(),
        "in_access_table": int(in_access_table),
        "has_sz": int(has_sz),
        "has_approved_request": int(has_req),
        "docs_complete": int(docs_complete),
        "status": "new",
    }

    req_id = add_request(row)
    st.success(f"Заявка отправлена: {req_id}")
    st.toast(f"Новая заявка: {req_id}", icon="📩")


if __name__ == "__main__":
    main()