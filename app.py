import os
import json
import uuid
from flask import Flask, request, render_template, redirect, url_for, send_from_directory
from werkzeug.utils import secure_filename

from utils.textract_utils import extract_text_textract_or_fallback
from utils.nlp_utils import analyze_entities_or_fallback, extract_skills_from_text
from utils.scoring_utils import compute_role_scores
from utils.helpers import allowed_file, save_parsed_output

import requests
from flask import jsonify

@app.route("/analyze-url", methods=["POST"])
def analyze_from_url():
    data = request.get_json()
    pdf_url = data.get("pdfUrl")

    if not pdf_url:
        return jsonify({"error": "pdfUrl missing"}), 400

    # download file from wix URL
    pdf_bytes = requests.get(pdf_url).content

    uid = str(uuid.uuid4())[:8]
    temp_path = f"data/{uid}.pdf"

    with open(temp_path, "wb") as f:
        f.write(pdf_bytes)

    # Extract text
    text = extract_text_textract_or_fallback(temp_path, CONFIG.get("AWS", {}))
    entities = analyze_entities_or_fallback(text, CONFIG.get("GCP", {}))
    skills = extract_skills_from_text(text)
    scores = compute_role_scores(skills, ROLE_TEMPLATES)

    result = {
        "id": uid,
        "skills": skills,
        "entities": entities,
        "scores": scores,
        "snippet": text[:1500]
    }

    return jsonify(result)

# Load config
with open("config.json") as f:
    CONFIG = json.load(f)

UPLOAD_FOLDER = CONFIG["APP"].get("UPLOAD_FOLDER", "data")
ALLOWED_EXTENSIONS = set(CONFIG["APP"].get("ALLOWED_EXTENSIONS", ["pdf", "txt"]))

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs("outputs", exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# load role templates
with open(os.path.join("data", "role_templates.json"), "r", encoding="utf-8") as f:
    ROLE_TEMPLATES = json.load(f)

@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")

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

        # Extract text (Textract if configured, else fallback)
        text = extract_text_textract_or_fallback(path, CONFIG.get("AWS", {}))

        # NLP: entities + skills (GCP NLP or fallback)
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
    else:
        return "File not allowed", 400

@app.route("/outputs/<path:filename>")
def download_output(filename):
    return send_from_directory("outputs", filename, as_attachment=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

