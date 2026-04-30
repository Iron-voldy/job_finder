from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field


class JobRecord(BaseModel):
    run_date: Optional[date] = None
    source: str = ""
    source_job_id: str = ""
    searched_role: str = ""
    matched_keyword: str = ""
    title: str = ""
    company: str = ""
    location: str = ""
    posted_text: str = ""
    posted_date: Optional[date] = None
    salary_text: str = ""
    job_type: str = ""
    work_mode: str = ""
    experience_text: str = ""
    description: str = ""
    skills: str = ""
    apply_method: str = ""
    apply_email: str = ""
    apply_url: str = ""
    phone_or_whatsapp: str = ""
    source_url: str = ""
    scraped_at: Optional[datetime] = None
    score: float = 0.0
    priority_score: float = 0.0
    priority_notes: str = ""
    company_review_rating: Optional[float] = None
    duplicate_key: str = ""
    notes: str = ""

    def to_dict(self) -> dict:
        data = {}
        for k, v in self.model_dump().items():
            if isinstance(v, (date, datetime)):
                data[k] = str(v)
            else:
                data[k] = v
        return data

    class Config:
        str_strip_whitespace = True
