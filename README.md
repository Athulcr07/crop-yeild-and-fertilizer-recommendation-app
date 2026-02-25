# Crop Yield Prediction & Fertilizer Recommendation

This project is a small full-stack web app that predicts crop yield and suggests fertilizers from farm input values.

## Tech Stack and Language Roles

- `Python` (backend): API server, crop logic, fertilizer suggestion logic, input validation.
- `Python` ML models:
  - `ExtraTreesRegressor`: predicts yield per hectare.
  - `GaussianNB`: recommends fertilizer category.
- `HTML` (frontend structure): page layout, form fields, results containers.
- `CSS` (frontend styling): theme, responsive layout, visual design and animations.
- `JavaScript` (frontend behavior): form submit handling, calling backend APIs, rendering results dynamically.

## Project Files

- `app.py`
  - Starts Flask server on `http://127.0.0.1:8080`
  - Serves frontend files
  - Trains ML models at startup from generated agronomic samples
  - Loads crop/fertilizer mapping data from `mapping.json`
  - Exposes API endpoints:
    - `GET /api/metadata`: returns crop list and fertilizer catalog
    - `POST /api/predict`: returns prediction + recommendations
- `index.html`
  - Main UI with input form and output cards
- `styles.css`
  - UI design and responsive styles
- `script.js`
  - Fetches metadata from Python backend
  - Sends prediction request to backend
  - Updates UI with response
- `requirements.txt`
  - Python dependency list (`Flask`)
- `mapping.json`
  - Central mapping file for crop profiles, fertilizer groups, and fertilizer-class product mapping

## How It Works

1. On page load, `script.js` calls `GET /api/metadata`.
2. Backend (`app.py`) returns available crop names and fertilizer groups.
3. User fills the form and submits.
4. `script.js` sends form data to `POST /api/predict`.
5. Backend validates inputs, computes estimated yield, and returns:
   - `estimatedYieldPerHa`
   - `estimatedTotalYield`
   - `fertilizerRecommendation`
   - `fertilizerNames`
   - `fertilizerHint`
   - `advisories`
   - `yieldModel` and `fertilizerModel`
6. Frontend renders these values in the results panel.

## Run Locally

1. Install dependencies:
   - `pip install -r requirements.txt`
2. Start server:
   - `python app.py`
3. Open in browser:
   - `http://127.0.0.1:8080`

## Public Deployment (Render)

1. Push this project to GitHub.
2. Go to Render and create a new `Web Service` from that GitHub repo.
3. Use:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
4. Deploy. Render will provide a public URL like:
   - `https://your-service-name.onrender.com`

## Input Rules

- `area` must be greater than `0`.
- `rainfall`, `nitrogen`, `phosphorus`, `potassium` cannot be negative.
- `cropType` must exist in backend crop list.

## Notes

- `__pycache__/` files are auto-generated and not required for the project source.
