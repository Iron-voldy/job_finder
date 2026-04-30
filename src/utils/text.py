from __future__ import annotations

import re
import unicodedata


def clean(text: str | None) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_for_compare(text: str) -> str:
    text = clean(text).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    tokens = sorted(text.split())
    return " ".join(tokens)


def extract_email(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    return m.group(0) if m else ""


def extract_phone(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"(?:\+94|0)[\s\-]?[0-9]{2,3}[\s\-]?[0-9]{6,7}", text)
    return m.group(0).strip() if m else ""


def extract_skills(text: str) -> str:
    skill_keywords = [
        "Python", "Java", "JavaScript", "TypeScript", "React", "Node.js",
        "SQL", "NoSQL", "MongoDB", "PostgreSQL", "MySQL", "Redis",
        "TensorFlow", "PyTorch", "Keras", "scikit-learn", "pandas", "numpy",
        "Docker", "Kubernetes", "AWS", "Azure", "GCP", "CI/CD", "Git",
        "Machine Learning", "Deep Learning", "NLP", "Computer Vision",
        "LLM", "GPT", "Transformer", "BERT", "RAG",
        "FastAPI", "Django", "Flask", "Spring Boot",
        "REST API", "GraphQL", "Microservices",
        "Spark", "Hadoop", "Kafka", "Airflow",
        "Power BI", "Tableau", "Excel",
        "Agile", "Scrum", "JIRA",
    ]
    found = []
    lower = text.lower()
    for skill in skill_keywords:
        if skill.lower() in lower:
            found.append(skill)
    return ", ".join(found)


def infer_job_type(text: str) -> str:
    lower = text.lower()
    if "intern" in lower:
        return "Internship"
    if "part-time" in lower or "part time" in lower:
        return "Part-time"
    if "contract" in lower or "freelance" in lower:
        return "Contract"
    if "full-time" in lower or "full time" in lower or "permanent" in lower:
        return "Full-time"
    return ""


def infer_work_mode(text: str) -> str:
    lower = text.lower()
    remote_terms = [
        "work from home", "work-from-home", "wfh", "home based", "home-based",
        "fully remote", "remote",
    ]
    if "remote" in lower and "hybrid" in lower:
        return "Hybrid"
    if any(term in lower for term in remote_terms):
        return "Remote"
    if "hybrid" in lower:
        return "Hybrid"
    if "on-site" in lower or "onsite" in lower or "office" in lower:
        return "On-site"
    return ""
