"""Train and serve the GPS + wind tree ensemble through a portable JSON model."""

import math

BOOSTING_NAME = "gradient_boosting"
BOOSTING_KIND = "hist_gradient_boosting"


def fit_boosting(features, targets, feature_names):
    from sklearn.ensemble import HistGradientBoostingRegressor

    estimator = HistGradientBoostingRegressor(
        loss="absolute_error",
        learning_rate=0.06,
        max_iter=120,
        max_leaf_nodes=15,
        min_samples_leaf=100,
        l2_regularization=1,
        early_stopping=False,
        random_state=1729,
    ).fit(features, targets)

    # scikit-learn 1.7.2 stores the shrinkage in the leaf values. Portable
    # inference adds each tree to the baseline in training order.
    trees = [
        [
            float(node["value"])
            if node["is_leaf"]
            else [
                int(node["feature_idx"]),
                float(node["num_threshold"]),
                int(node["left"]),
                int(node["right"]),
                bool(node["missing_go_to_left"]),
            ]
            for node in iteration[0].nodes
        ]
        for iteration in estimator._predictors
    ]
    return estimator, dict(
        kind=BOOSTING_KIND,
        features=feature_names,
        intercept=float(estimator._baseline_prediction.item()),
        trees=trees,
        parameters=estimator.get_params(),
        horizon_seconds=30,
        scope="first_upwind_only",
        training_partition="train",
    )


def predict_boosting(model, features):
    values = [features[name] for name in model["features"]]
    prediction = model["intercept"]
    for tree in model["trees"]:
        node = tree[0]
        while isinstance(node, list):
            feature, threshold, left, right, missing_go_to_left = node
            value = values[feature]
            go_left = missing_go_to_left if math.isnan(value) else value <= threshold
            node = tree[left if go_left else right]
        prediction += node
    return prediction
