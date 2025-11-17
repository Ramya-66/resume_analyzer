import os
import json
import uuid
import requests
from flask import Flask, request, render_template, redirect, url_for, send_from_directory
from werkzeug.utils import secure_filename

from utils.textract_utils import extract_text_textract_or_fallback
from utils.nlp_utils import analyze_entities_or_fallback, extract_skills_from_text
from utils.scoring_utils import compute_role_scores
from utils.helpers import allowed_file, save_parsed_output

# ---------------------------
# Load config
# ---------------------------
with open("config.json") as f:
    CONFIG = json.load(f)

UPLOAD_FOLDER = CONFIG["APP"].get("UPLOAD_FOLDER", "data")
ALLOWED_EXTENSIONS = set(CONFIG["APP"].get("ALLOWED_EXTENSIONS", ["pdf", "txt"]))

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs("outputs", exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Load role templates
with open(os.path.join("data", "role_templates.json"), "r", encoding="utf-8") as f:
    ROLE_TEMPLATES = json.load(f)

# ---------------------------
# ROOT PAGE
# ---------------------------
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


# ---------------------------
# FILE UPLOAD (HTML form) — /upload
# ---------------------------
@app.route("/upload", methods=["POST"])
def upload_resume():
    if "resume" not in request.files:
        return redirect(url_for("index"))

    file = request.files["resume"]
    if file.filename == "":
        return redirect(url_for("index"))

    if file and allowed_file(file.filename, ALLOWED_EXTENSIONS):
        filename = secure_filename(file.filename)
        uid = str(uuid.uuid4())[:8]
        saved_name = f"{uid}__{filename}"
        path = os.path.join(app.config["UPLOAD_FOLDER"], saved_name)
        file.save(path)

        # Extract text
        text = extract_text_textract_or_fallback(path, CONFIG.get("AWS", {}))

        # NLP
        entities = analyze_entities_or_fallback(text, CONFIG.get("GCP", {}))
        skills = extract_skills_from_text(text)

        # Scoring
        scores = compute_role_scores(skills, ROLE_TEMPLATES)

        parsed_output = {
            "id": uid,
            "filename": saved_name,
            "text_snippet": text[:2000],
            "entities": entities,
            "skills": skills,
            "scores": scores
        }

        outpath = os.path.join("outputs", f"parsed_{uid}.json")
        save_parsed_output(parsed_output, outpath)

        return render_template("result.html", parsed=parsed_output, role_templates=ROLE_TEMPLATES)

    return "File not allowed", 400


# ---------------------------
# API: ANALYZE RESUME URL — /analyze-url
# (Used by Wix → Render → Flask)
# ---------------------------
@app.route("/analyze-url", methods=["POST"])
def analyze_url():
    data = request.get_json()

    if not data or "file_url" not in data:
        return {"error": "file_url is required"}, 400

    file_url = data["file_url"]

    # Download file from URL
    try:
        response = requests.get(file_url)
        if response.status_code != 200:
            return {"error": "Failed to download resume"}, 400
    except Exception as e:
        return {"error": str(e)}, 500

    # Save file temporarily
    uid = str(uuid.uuid4())[:8]
    filename = f"{uid}.pdf"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)

    with open(filepath, "wb") as f:
        f.write(response.content)

    # Extract text
    text = extract_text_textract_or_fallback(filepath, CONFIG.get("AWS", {}))

    # NLP
    entities = analyze_entities_or_fallback(text, CONFIG.get("GCP", {}))
    skills = extract_skills_from_text(text)

    # Scoring
    scores = compute_role_scores(skills, ROLE_TEMPLATES)

    # Response for API
    return {
        "id": uid,
        "skills": skills,
        "entities": entities,
        "scores": scores,
        "text_snippet": text[:2000]
    }, 200


# ---------------------------
# DOWNLOAD /outputs/<file>
# ---------------------------
@app.route("/outputs/<path:filename>")
def download_output(filename):
    return send_from_directory("outputs", filename, as_attachment=True)


# ---------------------------
# RUN SERVER
# ---------------------------
if __name__ == "__main__":
    app.run(debug=True, port=5000)
