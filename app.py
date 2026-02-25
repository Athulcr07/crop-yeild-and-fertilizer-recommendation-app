from flask import Flask, jsonify, request, send_from_directory
import json
from pathlib import Path
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.naive_bayes import GaussianNB

app = Flask(__name__, static_folder=".", static_url_path="")

MAPPING_PATH = Path(__file__).with_name("mapping.json")


def load_mappings():
    with MAPPING_PATH.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return (
        data["crop_profiles"],
        data["fertilizer_guide"],
        data["fertilizer_class_to_products"],
        data["fert_classes"],
    )


CROP_PROFILES, FERTILIZER_GUIDE, FERTILIZER_CLASS_TO_PRODUCTS, FERT_CLASSES = load_mappings()
CROP_INDEX = {name: idx for idx, name in enumerate(CROP_PROFILES.keys())}
FERT_INDEX = {name: idx for idx, name in enumerate(FERT_CLASSES)}


def clamp(value: float, min_value: float, max_value: float) -> float:
    return max(min_value, min(max_value, value))


def env_score(input_value: float, optimal: float, tolerance: float) -> float:
    diff = abs(input_value - optimal)
    score = 1 - (diff / tolerance)
    return clamp(score, 0.55, 1.1)


def build_advisories(crop: dict, rainfall: float, temperature: float, add_n: float, add_p: float, add_k: float):
    notes = []

    if rainfall < crop["optimalRain"] * 0.7:
        notes.append("Rainfall is below ideal range. Plan supplemental irrigation or mulch to conserve moisture.")
    elif rainfall > crop["optimalRain"] * 1.3:
        notes.append("Rainfall is above ideal range. Improve field drainage and monitor fungal pressure.")

    if temperature < crop["optimalTemp"] - 5 or temperature > crop["optimalTemp"] + 5:
        notes.append("Temperature is outside the optimal range. Prefer tolerant varieties or adjust sowing window.")

    if add_n > 0 or add_p > 0 or add_k > 0:
        notes.append("Use split fertilizer scheduling and re-check nutrient status during vegetative growth.")

    if not notes:
        notes.append("Conditions are favorable. Keep routine scouting and integrated pest management.")

    return notes


def _heuristic_yield_per_ha(payload: dict, crop: dict) -> float:
    rain_factor = env_score(payload["rainfall"], crop["optimalRain"], crop["optimalRain"] * 0.7)
    temp_factor = env_score(payload["temperature"], crop["optimalTemp"], 12)
    n_factor = clamp(payload["nitrogen"] / crop["n"], 0.6, 1.08)
    p_factor = clamp(payload["phosphorus"] / crop["p"], 0.6, 1.08)
    k_factor = clamp(payload["potassium"] / crop["k"], 0.6, 1.08)
    nutrient_factor = (n_factor + p_factor + k_factor) / 3
    return crop["baseYield"] * rain_factor * temp_factor * nutrient_factor


def _label_fertilizer_class(crop: dict, n: float, p: float, k: float) -> str:
    dn = max(0.0, crop["n"] - n)
    dp = max(0.0, crop["p"] - p)
    dk = max(0.0, crop["k"] - k)
    total = dn + dp + dk
    if total < 20:
        return "balanced"
    major = [dn > 25, dp > 20, dk > 20]
    if sum(major) >= 2:
        return "npk_boost"
    if dn >= dp and dn >= dk:
        return "nitrogen"
    if dp >= dn and dp >= dk:
        return "phosphorus"
    return "potassium"


def train_models():
    rng = np.random.default_rng(42)
    x_yield = []
    y_yield = []
    x_fert = []
    y_fert = []

    for crop_name, crop in CROP_PROFILES.items():
        crop_idx = CROP_INDEX[crop_name]
        for _ in range(220):
            area = float(rng.uniform(0.5, 8.0))
            rainfall = float(rng.normal(crop["optimalRain"], crop["optimalRain"] * 0.22))
            temperature = float(rng.normal(crop["optimalTemp"], 4.5))
            nitrogen = float(rng.normal(crop["n"], crop["n"] * 0.28))
            phosphorus = float(rng.normal(crop["p"], crop["p"] * 0.28))
            potassium = float(rng.normal(crop["k"], crop["k"] * 0.28))

            rainfall = max(0.0, rainfall)
            nitrogen = max(0.0, nitrogen)
            phosphorus = max(0.0, phosphorus)
            potassium = max(0.0, potassium)

            payload = {
                "cropType": crop_name,
                "area": area,
                "rainfall": rainfall,
                "temperature": temperature,
                "nitrogen": nitrogen,
                "phosphorus": phosphorus,
                "potassium": potassium,
            }

            yield_per_ha = _heuristic_yield_per_ha(payload, crop)
            fert_class = _label_fertilizer_class(crop, nitrogen, phosphorus, potassium)

            x_yield.append([crop_idx, area, rainfall, temperature, nitrogen, phosphorus, potassium])
            y_yield.append(yield_per_ha)

            x_fert.append([crop_idx, rainfall, temperature, nitrogen, phosphorus, potassium])
            y_fert.append(FERT_INDEX[fert_class])

    yield_model = ExtraTreesRegressor(
        n_estimators=300,
        random_state=42,
        min_samples_leaf=2,
    )
    fert_model = GaussianNB()
    yield_model.fit(np.array(x_yield), np.array(y_yield))
    fert_model.fit(np.array(x_fert), np.array(y_fert))
    return yield_model, fert_model


YIELD_MODEL, FERT_MODEL = train_models()


def predict(payload: dict):
    crop_type = payload["cropType"]
    crop = CROP_PROFILES.get(crop_type)
    if not crop:
        raise ValueError("Unsupported crop type.")

    crop_idx = CROP_INDEX[crop_type]
    yield_features = np.array(
        [[crop_idx, payload["area"], payload["rainfall"], payload["temperature"], payload["nitrogen"], payload["phosphorus"], payload["potassium"]]]
    )
    estimated_yield_per_ha = float(YIELD_MODEL.predict(yield_features)[0])
    estimated_total_yield = estimated_yield_per_ha * payload["area"]

    add_n = max(0, crop["n"] - payload["nitrogen"])
    add_p = max(0, crop["p"] - payload["phosphorus"])
    add_k = max(0, crop["k"] - payload["potassium"])

    fert_features = np.array(
        [[crop_idx, payload["rainfall"], payload["temperature"], payload["nitrogen"], payload["phosphorus"], payload["potassium"]]]
    )
    fert_class_idx = int(FERT_MODEL.predict(fert_features)[0])
    fert_class = FERT_CLASSES[fert_class_idx]
    fertilizer_names = FERTILIZER_CLASS_TO_PRODUCTS[fert_class]

    fertilizer_recommendation = (
        "Current nutrient levels are close to target. Apply maintenance dose with organic compost."
        if add_n + add_p + add_k < 20
        else f"Apply approximately N:{round(add_n)} kg/ha, P:{round(add_p)} kg/ha, K:{round(add_k)} kg/ha in split doses."
    )

    return {
        "estimatedYieldPerHa": estimated_yield_per_ha,
        "estimatedTotalYield": estimated_total_yield,
        "fertilizerRecommendation": fertilizer_recommendation,
        "fertilizerNames": fertilizer_names,
        "fertilizerModelClass": fert_class,
        "yieldModel": "ExtraTreesRegressor",
        "fertilizerModel": "GaussianNB",
        "fertilizerHint": "Split fertilizer between basal and vegetative stages to improve uptake.",
        "advisories": build_advisories(crop, payload["rainfall"], payload["temperature"], add_n, add_p, add_k),
    }


@app.post("/api/predict")
def predict_route():
    payload = request.get_json(silent=True) or {}
    required_fields = ["cropType", "area", "rainfall", "temperature", "nitrogen", "phosphorus", "potassium"]

    for field in required_fields:
        if field not in payload:
            return jsonify({"error": f"Missing field: {field}"}), 400

    try:
        normalized = {
            "cropType": str(payload["cropType"]),
            "area": float(payload["area"]),
            "rainfall": float(payload["rainfall"]),
            "temperature": float(payload["temperature"]),
            "nitrogen": float(payload["nitrogen"]),
            "phosphorus": float(payload["phosphorus"]),
            "potassium": float(payload["potassium"]),
        }
    except (TypeError, ValueError):
        return jsonify({"error": "All numeric fields must be valid numbers."}), 400

    if normalized["area"] <= 0:
        return jsonify({"error": "Land area must be greater than zero."}), 400

    if any(normalized[key] < 0 for key in ["rainfall", "nitrogen", "phosphorus", "potassium"]):
        return jsonify({"error": "Rainfall and nutrient values cannot be negative."}), 400

    try:
        result = predict(normalized)
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.get("/api/metadata")
def metadata_route():
    return jsonify(
        {
            "crops": sorted(CROP_PROFILES.keys()),
            "fertilizers": FERTILIZER_GUIDE,
        }
    ), 200


@app.get("/")
def index():
    return send_from_directory(".", "index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
