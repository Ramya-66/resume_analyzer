from collections import defaultdict

def compute_role_scores(skills_extracted, role_templates):
    """
    Simple rule-based scoring:
    score = matched_skills_count / total_role_skills
    returns list of roles sorted by score desc
    """
    results = []
    for role_name, template in role_templates.items():
        required = [s.lower() for s in template.get("skills", [])]
        if not required:
            continue
        matched = [s for s in skills_extracted if s.lower() in required]
        score = len(matched) / len(required)
        results.append({
            "role": role_name,
            "score": round(score, 3),
            "matched_skills": matched,
            "required_skills": required
        })
    results_sorted = sorted(results, key=lambda x: x["score"], reverse=True)
    return results_sorted
