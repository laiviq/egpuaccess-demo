import re
from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)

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

def teacher_label(row) -> str:
    if row["email_domain"] == "external":
        return "deny"
    if row["in_access_table"] == 0:
        return "deny"
    if row["has_sz"] == 0 and row["has_approved_request"] == 0:
        return "deny"

    if row["docs_complete"] == 1 and (row["has_sz"] == 1 or row["has_approved_request"] == 1):
        if row["position_norm"] == "other":
            return "review"
        return "allow"

    return "review"


def gen_fio(n: int) -> tuple[list[str], list[str]]:
    last_m = ["Иванов", "Петров", "Сидоров", "Кузнецов", "Смирнов", "Попов", "Соколов", "Лебедев", "Козлов", "Новиков"]
    last_f = ["Иванова", "Петрова", "Сидорова", "Кузнецова", "Смирнова", "Попова", "Соколова", "Лебедева", "Козлова", "Новикова"]

    first_m = ["Иван", "Павел", "Алексей", "Дмитрий", "Сергей", "Андрей", "Николай", "Егор", "Роман", "Олег"]
    first_f = ["Анна", "Елена", "Мария", "Ольга", "Наталья", "Ирина", "Татьяна", "Светлана", "Ксения", "Дарья"]

    patr_m = ["Иванович", "Павлович", "Алексеевич", "Дмитриевич", "Сергеевич", "Андреевич", "Николаевич", "Егорович", "Романович", "Олегович"]
    patr_f = ["Ивановна", "Павловна", "Алексеевна", "Дмитриевна", "Сергеевна", "Андреевна", "Николаевна", "Егоровна", "Романовна", "Олеговна"]

    is_male = RNG.choice([1, 0], size=n, p=[0.7, 0.3])

    fio_list = []
    username_list = []
    for i in range(n):
        if is_male[i] == 1:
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

        fio_list.append(fio)
        username_list.append(username)

    return fio_list, username_list


def make_email(username: str, is_corp: int) -> str:
    if is_corp:
        suffix = str(RNG.integers(1, 99)) if RNG.random() < 0.15 else ""
        return f"{username}{suffix}@bashkirenergo.ru"
    else:
        ext_domains = ["gmail.com", "mail.ru", "yandex.ru", "outlook.com"]
        return f"{username}{RNG.integers(1,999)}@{RNG.choice(ext_domains)}"


def make_synthetic(n: int = 30000) -> pd.DataFrame:
    orgs = ['ООО "Башкирэнерго"', 'ООО "БСК"', 'ООО "БЭСК Инжиниринг"', 'АО "БЭСК"']
    org_name = RNG.choice(orgs, size=n, p=[0.55, 0.20, 0.15, 0.10])

    fio_list, username_list = gen_fio(n)

    corp = RNG.choice([1, 0], size=n, p=[0.93, 0.07]).astype(int)
    emails = [make_email(username_list[i], corp[i]) for i in range(n)]

    in_access_table = RNG.choice([1, 0], size=n, p=[0.90, 0.10]).astype(int)

    doc_mode = RNG.choice(["sz", "req", "both", "none"], size=n, p=[0.48, 0.42, 0.03, 0.07])
    has_sz = np.isin(doc_mode, ["sz", "both"]).astype(int)
    has_req = np.isin(doc_mode, ["req", "both"]).astype(int)

    docs_complete = RNG.choice([1, 0], size=n, p=[0.92, 0.08]).astype(int)

    pos_templates = [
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
    ]
    positions = RNG.choice(
        pos_templates,
        size=n,
        p=[0.10, 0.06, 0.16, 0.26, 0.10, 0.12, 0.07, 0.05, 0.05, 0.03]
    )

    df = pd.DataFrame({
        "fio": fio_list,
        "org_name": org_name,
        "position": positions,
        "email": emails,
        "in_access_table": in_access_table,
        "has_sz": has_sz,
        "has_approved_request": has_req,
        "docs_complete": docs_complete,
    })

    df["email_domain"] = df["email"].map(email_domain)
    df["position_norm"] = df["position"].map(position_norm)

    df["label"] = df.apply(teacher_label, axis=1)

    noise_idx = RNG.choice(df.index, size=int(0.03 * n), replace=False)
    for i in noise_idx:
        if df.at[i, "label"] == "allow":
            df.at[i, "label"] = "review"
        elif df.at[i, "label"] == "deny" and RNG.random() < 0.4:
            df.at[i, "label"] = "review"

    return df


def main():
    root = Path(__file__).resolve().parents[1]
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    df = make_synthetic(30000)
    out = data_dir / "train.csv"
    df.to_csv(out, index=False)

    print(f"Saved: {out}")
    print(df["label"].value_counts(normalize=True).round(3))

if __name__ == "__main__":
    main()