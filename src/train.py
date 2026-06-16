from pathlib import Path

import pandas as pd
from catboost import CatBoostClassifier, Pool
from sklearn.metrics import classification_report, confusion_matrix


FEATURES = [
    "in_access_table",
    "has_sz",
    "has_approved_request",
    "docs_complete",
    "email_domain",
    "position_norm",
]
CAT_FEATURES = ["email_domain", "position_norm"]


def main():
    root = Path(__file__).resolve().parents[1]
    data_path = root / "data" / "train.csv"
    models_dir = root / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(data_path)

    df["email_domain"] = df["email_domain"].fillna("external")
    df["position_norm"] = df["position_norm"].fillna("other")

    df = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    split = int(len(df) * 0.8)
    train_df = df.iloc[:split]
    test_df = df.iloc[split:]

    X_train, y_train = train_df[FEATURES], train_df["label"]
    X_test, y_test = test_df[FEATURES], test_df["label"]

    train_pool = Pool(X_train, y_train, cat_features=CAT_FEATURES)
    test_pool = Pool(X_test, y_test, cat_features=CAT_FEATURES)

    class_weights = {"allow": 3.0, "deny": 1.0, "review": 1.6}

    model = CatBoostClassifier(
        loss_function="MultiClass",
        iterations=700,
        depth=6,
        learning_rate=0.07,
        random_seed=42,
        class_weights=class_weights,
        eval_metric="TotalF1",
        verbose=100,
    )

    model.fit(train_pool, eval_set=test_pool, use_best_model=True)

    preds = model.predict(X_test)
    print("\n=== Classification report ===")
    print(classification_report(y_test, preds))

    print("\n=== Confusion matrix (rows=true, cols=pred) ===")
    labels = ["allow", "deny", "review"]
    print(pd.DataFrame(confusion_matrix(y_test, preds, labels=labels), index=labels, columns=labels))

    model_path = models_dir / "catboost_epgu.cbm"
    model.save_model(model_path)
    print(f"\nSaved model: {model_path}")

    (models_dir / "features.txt").write_text("\n".join(FEATURES), encoding="utf-8")
    print(f"Saved features: {models_dir / 'features.txt'}")


if __name__ == "__main__":
    main()