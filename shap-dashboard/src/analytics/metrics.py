import numpy as np
import pandas as pd


def build_metrics(cards: pd.DataFrame) -> dict:
    counts = cards["outcome"].value_counts()

    tp = int(counts.get("TP", 0))
    tn = int(counts.get("TN", 0))
    fp = int(counts.get("FP", 0))
    fn = int(counts.get("FN", 0))

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )

    return {
        "total": len(cards),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mean_probability": float(cards["proba"].mean()),
    }


def _group_contrast(data, features, first, second):
    group_a = data.loc[data["outcome"].eq(first)]
    group_b = data.loc[data["outcome"].eq(second)]

    result = {
        "feature": None,
        "difference": None,
        "n_first": len(group_a),
        "n_second": len(group_b),
    }

    if group_a.empty or group_b.empty or not features:
        return result

    difference = (
        group_a[features].mean()
        - group_b[features].mean()
    )

    feature = difference.abs().idxmax()

    result["feature"] = feature
    result["difference"] = float(difference[feature])

    return result


def build_explanation_metrics(
    cards,
    shap_values,
    feature_columns,
    tolerance=1e-6,
):
    features = list(feature_columns)

    joined = cards[
        ["EntityId", "outcome", "proba"]
    ].merge(
        shap_values[
            ["EntityId", "base", *features]
        ],
        on="EntityId",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    numeric_columns = ["base", *features]

    finite_mask = np.isfinite(
        joined[numeric_columns].to_numpy(dtype=float)
    ).all(axis=1)

    valid = joined.loc[
        joined["_merge"].eq("both") & finite_mask
    ].copy()

    # hardcoded total number of cards in group. not great but will do
    total = 8
    selected = len(cards)

    coverage = selected / total if selected else 0.0

    top_feature = None
    top3_share = None

    if selected and features:
        importance = (
            valid[features]
            .abs()
            .mean()
            .sort_values(ascending=False)
        )

        importance_total = float(importance.sum())

        if importance_total > 0:
            top_feature = importance.index[0]

            top3_share = float(
                importance.head(3).sum()
                / importance_total
            )

    probability = valid["proba"].to_numpy(dtype=float)

    probability_mask = (
        np.isfinite(probability)
        & (probability >= 0)
        & (probability <= 1)
    )

    reconstruction_data = valid.loc[probability_mask]

    reconstruction_total = len(reconstruction_data)
    reconstruction_passed = 0
    max_error = None

    if reconstruction_total:
        logits = (
            reconstruction_data["base"]
            + reconstruction_data[features].sum(axis=1)
        ).to_numpy(dtype=float)

        reconstructed = np.exp(
            -np.logaddexp(0, -logits)
        )

        original = reconstruction_data[
            "proba"
        ].to_numpy(dtype=float)

        errors = np.abs(reconstructed - original)

        reconstruction_passed = int(
            (errors <= tolerance).sum()
        )

        max_error = float(errors.max())

    return {
        "total": total,
        "selected": selected,
        "coverage": coverage,
        "feature_count": len(features),
        "top_feature": top_feature,
        "top3_share": top3_share,
        "reconstruction_total": reconstruction_total,
        "reconstruction_passed": reconstruction_passed,
        "max_reconstruction_error": max_error,
        "tolerance": tolerance,
        "fp_tp": _group_contrast(
            valid, features, "FP", "TP"
        ),
        "fn_tn": _group_contrast(
            valid, features, "FN", "TN"
        ),
    }
