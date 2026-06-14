from app.ml.predictor_real import predict_delay


def build_adaptive_feature_payload(
    duration: int,
    baseline_inflow: dict,
    options: dict,
) -> dict:
    north = float(baseline_inflow.get("north", 0))
    south = float(baseline_inflow.get("south", 0))
    east = float(baseline_inflow.get("east", 0))
    west = float(baseline_inflow.get("west", 0))

    ns_total = north + south
    ew_total = east + west
    total_inflow = ns_total + ew_total

    return {
        "run_type": "adaptive",
        "duration": int(duration),
        "north": north,
        "south": south,
        "east": east,
        "west": west,
        "ns_total": ns_total,
        "ew_total": ew_total,
        "total_inflow": total_inflow,
        "ns_green": 0,
        "ew_green": 0,
        "all_red": float(options.get("all_red", 2)),
        "min_green": float(options.get("min_green", 10)),
        "max_green": float(options.get("max_green", 60)),
        "review_interval": float(options.get("review_interval", 10)),
        "service_time": float(options.get("service_time", 2.0)),
    }


def predict_adaptive_delay(duration: int, baseline_inflow: dict, options: dict) -> float:
    payload = build_adaptive_feature_payload(duration, baseline_inflow, options)
    preds = predict_delay(payload)

    rf = float(preds["random_forest_predicted_delay"])
    gb = float(preds["gradient_boosting_predicted_delay"])

    # simple ensemble average
    return (rf + gb) / 2.0