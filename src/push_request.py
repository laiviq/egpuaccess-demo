from pathlib import Path
from datetime import datetime
import re

import numpy as np
import pandas as pd

RNG = np.random.default_rng()


ORGS = ['ООО "Башкирэнерго"', 'ООО "БСК"', 'ООО "БЭСК Инжиниринг"', 'АО "БЭСК"']
POSITIONS = [
    "Начальник отдела",
    "Руководитель группы",
    "Ведущий инженер",
    "Инженер",
    "Техник",
    "Специалист",
    "Менеджер проекта",
    "Экономист",
    "Системный администратор",
    "Аналитик",
    "Гуру интеграций и магии",  # иногда странные
]


def gen_fio() -> tuple[str, str]:
    last_m = ["Иванов", "Петров", "Сидоров", "Кузнецов", "Смирнов", "Попов", "Соколов", "Лебедев", "Козлов", "Новиков"]
    last_f = ["Иванова", "Петрова", "Сидорова", "Кузнецова", "Смирнова", "Попова", "Соколова", "Лебедева", "Козлова", "Новикова"]

    first_m = ["Иван", "Павел", "Алексей", "Дмитрий", "Сергей", "Андрей", "Николай", "Егор", "Роман", "Олег"]
    first_f = ["Анна", "Елена", "Мария", "Ольга", "Наталья", "Ирина", "Татьяна", "Светлана", "Ксения", "Дарья"]

    patr_m = ["Иванович", "Павлович", "Алексеевич", "Дмитриевич", "Сергеевич", "Андреевич", "Николаевич", "Егорович", "Романович", "Олегович"]
    patr_f = ["Ивановна", "Павловна", "Алексеевна", "Дмитриевна", "Сергеевна", "Андреевна", "Николаевна", "Егоровна", "Романовна", "Олеговна"]

    is_male = RNG.choice([1, 0], p=[0.7, 0.3])
    if is_male == 1:
        last = RNG.choice(last_m)
        first = RNG.choice(first_m)
        patr = RNG.choice(patr_m)
    else:
        last = RNG.choice(last_f)
        first = RNG.choice(first_f)
        patr = RNG.choice(patr_f)

    fio = f"{last} {first} {patr}"

    initials = (first[0] + patr[0]).lower()
    username = f"{re.sub(r'[^а-яА-ЯёЁ]', '', last).lower()}_{initials}"
    return fio, username


def make_email(username: str, corp: bool) -> str:
    if corp:
        suffix = str(RNG.integers(1, 99)) if RNG.random() < 0.20 else ""
        return f"{username}{suffix}@bashkirenergo.ru"
    ext_domains = ["gmail.com", "mail.ru", "yandex.ru", "outlook.com"]
    return f"{username}{RNG.integers(1,999)}@{RNG.choice(ext_domains)}"


def ensure_file(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        df = pd.DataFrame(columns=[
            "request_id", "created_at", "org_name", "fio", "position", "email",
            "in_access_table", "has_sz", "has_approved_request", "docs_complete", "status"
        ])
        df.to_csv(path, index=False)


def main():
    root = Path(__file__).resolve().parents[1]
    path = root / "data" / "requests.csv"
    ensure_file(path)

    df = pd.read_csv(path)

    # request_id
    next_num = len(df) + 1
    req_id = f"REQ-{next_num:04d}"

    # random fields
    org_name = RNG.choice(ORGS, p=[0.55, 0.20, 0.15, 0.10])
    fio, username = gen_fio()

    # email: чаще корпоративный
    corp = RNG.random() < 0.93
    email = make_email(username, corp)

    position = RNG.choice(POSITIONS, p=[0.10, 0.06, 0.16, 0.26, 0.10, 0.12, 0.07, 0.05, 0.05, 0.02, 0.01])

    # flags (реалистично)
    in_access_table = int(RNG.random() < 0.90)

    # документы: чаще либо СЗ, либо заявка
    doc_mode = RNG.choice(["sz", "req", "both", "none"], p=[0.48, 0.42, 0.03, 0.07])
    has_sz = int(doc_mode in ["sz", "both"])
    has_req = int(doc_mode in ["req", "both"])

    docs_complete = int(RNG.random() < 0.92)

    row = {
        "request_id": req_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "org_name": org_name,
        "fio": fio,
        "position": position,
        "email": email,
        "in_access_table": in_access_table,
        "has_sz": has_sz,
        "has_approved_request": has_req,
        "docs_complete": docs_complete,
        "status": "new",
    }

    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    df.to_csv(path, index=False)

    print(f"Добавлена заявка: {req_id}")
    print(row)


if __name__ == "__main__":
    main()