const jsLoadStatus = document.getElementById("jsLoadStatus");
if (jsLoadStatus) {
  jsLoadStatus.textContent = "JavaScript status: loaded.";
}
const form = document.getElementById("predictForm");
const placeholder = document.getElementById("placeholder");
const results = document.getElementById("results");
const submitBtn = document.getElementById("submitBtn");

const yieldPerHectare = document.getElementById("yieldPerHectare");
const totalYield = document.getElementById("totalYield");
const fertilizerDose = document.getElementById("fertilizerDose");
const fertilizerNames = document.getElementById("fertilizerNames");
const fertilizerHint = document.getElementById("fertilizerHint");
const advisoryList = document.getElementById("advisoryList");

const API_URL = "/api/predict";
const METADATA_URL = "/api/metadata";

async function loadMetadata() {
  const cropSelect = document.getElementById("cropType");
  if (!cropSelect) {
    return;
  }

  try {
    const response = await fetch(METADATA_URL);
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Failed to load metadata.");
    }

    const crops = Array.isArray(data.crops) ? data.crops : [];
    cropSelect.innerHTML = '<option value="">Select crop</option>';
    crops.forEach((crop) => {
      const option = document.createElement("option");
      option.value = crop;
      option.textContent = crop;
      cropSelect.appendChild(option);
    });
  } catch (error) {
    console.error(error);
    if (jsLoadStatus) {
      jsLoadStatus.textContent = "JavaScript status: loaded (metadata fetch failed).";
    }
  }
}

function renderOutput(data, area) {
  yieldPerHectare.textContent = `${data.estimatedYieldPerHa.toFixed(2)} tons/ha`;
  totalYield.textContent = `Estimated total production: ${data.estimatedTotalYield.toFixed(2)} tons for ${area.toFixed(2)} ha.`;
  fertilizerDose.textContent = data.fertilizerRecommendation;
  fertilizerNames.textContent = `Suggested fertilizer products: ${(data.fertilizerNames || []).join(", ")}`;
  fertilizerHint.textContent = data.fertilizerHint;

  advisoryList.innerHTML = "";
  data.advisories.forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    advisoryList.appendChild(li);
  });

  placeholder.classList.add("hidden");
  results.classList.remove("hidden");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = "Calculating...";
  }

  const payload = {
    cropType: document.getElementById("cropType").value,
    area: Number(document.getElementById("area").value),
    rainfall: Number(document.getElementById("rainfall").value),
    temperature: Number(document.getElementById("temperature").value),
    nitrogen: Number(document.getElementById("nitrogen").value),
    phosphorus: Number(document.getElementById("phosphorus").value),
    potassium: Number(document.getElementById("potassium").value)
  };

  try {
    const numericValues = [
      payload.area,
      payload.rainfall,
      payload.temperature,
      payload.nitrogen,
      payload.phosphorus,
      payload.potassium
    ];
    if (!payload.cropType || numericValues.some((value) => Number.isNaN(value))) {
      throw new Error("Please provide valid input values.");
    }
    if (payload.area <= 0) {
      throw new Error("Land area must be greater than zero.");
    }
    if ([payload.rainfall, payload.nitrogen, payload.phosphorus, payload.potassium].some((value) => value < 0)) {
      throw new Error("Rainfall and nutrient values cannot be negative.");
    }

    const response = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Backend request failed.");
    }

    renderOutput(data, payload.area);
  } catch (error) {
    placeholder.classList.remove("hidden");
    placeholder.textContent = error.message || "Prediction failed. Ensure the Python server is running and try again.";
    results.classList.add("hidden");
    console.error(error);
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "Predict & Recommend";
    }
  }
});

loadMetadata();


