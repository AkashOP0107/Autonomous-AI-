import pandas as pd
import joblib

from pathlib import Path
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

DATA_PATH = Path(
    "data/processed/network_fault_dataset.csv"
)

MODEL_DIR = Path("models")
MODEL_DIR.mkdir(exist_ok=True)

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]


def main():

    print("=" * 60)
    print(" XGBOOST NETWORK FAULT MODEL TRAINING")
    print("=" * 60)

    df = pd.read_csv(DATA_PATH)

    X = df[FEATURES]
    y = df["fault_type"]

    encoder = LabelEncoder()
    y_encoded = encoder.fit_transform(y)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y_encoded,
        test_size=0.20,
        random_state=42,
        stratify=y_encoded
    )

    print("\nTraining records:", len(X_train))
    print("Testing records:", len(X_test))
    print("Features:", FEATURES)
    print("Classes:", list(encoder.classes_))

    model = XGBClassifier(
        n_estimators=150,
        max_depth=5,
        learning_rate=0.1,
        objective="multi:softprob",
        num_class=len(encoder.classes_),
        eval_metric="mlogloss",
        random_state=42,
        n_jobs=2
    )

    print("\nTraining XGBoost model...")

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    accuracy = accuracy_score(
        y_test,
        predictions
    )

    print("\nMODEL EVALUATION")
    print("-" * 40)

    print(f"Accuracy: {accuracy * 100:.2f}%")

    print("\nClassification Report:")

    print(
        classification_report(
            y_test,
            predictions,
            labels=list(range(len(encoder.classes_))),
            target_names=encoder.classes_,
            zero_division=0
        )
    )

    print("\nConfusion Matrix:")

    print(
        confusion_matrix(
            y_test,
            predictions
        )
    )

    print("\nFeature Importance:")

    importance = pd.Series(
        model.feature_importances_,
        index=FEATURES
    ).sort_values(ascending=False)

    print(importance)

    joblib.dump(
        model,
        MODEL_DIR / "fault_prediction_model.pkl"
    )

    joblib.dump(
        encoder,
        MODEL_DIR / "fault_label_encoder.pkl"
    )

    joblib.dump(
        FEATURES,
        MODEL_DIR / "fault_features.pkl"
    )

    print("\nSaved model files:")
    print("models/fault_prediction_model.pkl")
    print("models/fault_label_encoder.pkl")
    print("models/fault_features.pkl")

    print("\nXGBoost training completed!")


if __name__ == "__main__":
    main()

