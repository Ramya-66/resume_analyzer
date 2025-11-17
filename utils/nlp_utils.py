import os
import re

# Try GCP client import
try:
    from google.cloud import language_v1
    GCP_AVAILABLE = True
except Exception:
    GCP_AVAILABLE = False

# spaCy fallback
try:
    import spacy
    nlp_spacy = spacy.load("en_core_web_sm")
    SPACY_AVAILABLE = True
except Exception:
    SPACY_AVAILABLE = False

# Basic skills keyword list (could be extended)
COMMON_SKILLS = [
    "python", "java", "c++", "c#", "javascript", "react", "angular", "node",
    "aws", "gcp", "azure", "docker", "kubernetes", "sql", "nosql", "pandas",
    "numpy", "tensorflow", "pytorch", "git", "linux", "rest", "graphql", "html",
    "css", "machine learning", "deep learning", "nlp", "computer vision"
]

def analyze_entities_gcp(text, gcp_config):
    client = language_v1.LanguageServiceClient.from_service_account_file(
        gcp_config.get("CREDENTIALS_JSON_PATH")
    )
    document = language_v1.Document(content=text, type_=language_v1.Document.Type.PLAIN_TEXT)
    response = client.analyze_entities(document=document)
    entities = []
    for ent in response.entities:
        entities.append({
            "name": ent.name,
            "type": language_v1.Entity.Type(ent.type_).name,
            "salience": ent.salience
        })
    return entities

def analyze_entities_spacy(text):
    docs = nlp_spacy(text)
    entities = []
    for ent in docs.ents:
        entities.append({"name": ent.text, "label": ent.label_})
    return entities

def analyze_entities_or_fallback(text, gcp_config):
    use_gcp = gcp_config.get("USE_GCP_NLP", False)
    if use_gcp and GCP_AVAILABLE and gcp_config.get("CREDENTIALS_JSON_PATH"):
        try:
            return analyze_entities_gcp(text, gcp_config)
        except Exception as e:
            print("GCP NLP failed:", e)
    if SPACY_AVAILABLE:
        try:
            return analyze_entities_spacy(text)
        except Exception as e:
            print("spaCy failed:", e)
    # Very basic fallback: extract capitalized phrases as entities
    caps = re.findall(r"\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})*)\b", text)
    # dedupe and return
    seen = set()
    ents = []
    for c in caps:
        if c.lower() not in seen:
            seen.add(c.lower())
            ents.append({"name": c, "label": "PROPER_NOUN"})
    return ents

def extract_skills_from_text(text):
    """
    Simple keyword matching to extract skills from text.
    Lowercased; counts occurrences.
    """
    t = text.lower()
    found = {}
    for skill in COMMON_SKILLS:
        if skill in t:
            found[skill] = found.get(skill, 0) + t.count(skill)
    # sort skills by count desc
    skills_sorted = sorted(found.items(), key=lambda x: x[1], reverse=True)
    return [s[0] for s in skills_sorted]
