from __future__ import annotations

import os
import io
from typing import List, Optional, Any

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())  # loads backend/.env into environment


from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from PyPDF2 import PdfReader
from rapidfuzz import process


import sys
sys.path.append(os.path.dirname(__file__))

from services.jsearch import search_jobs  # noqa: E402

app = FastAPI(title="Path in Motion API")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



class JobItem(BaseModel):
    title: str
    company: str
    location: str
    employment_type: str
    description: str
    apply_url: str
    score: float = 0.0


class JobQuery(BaseModel):
    query: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    limit: int = 10


class JobSearchResponse(BaseModel):
    count: int
    results: List[JobItem]
    source: str  # "live" or "demo"
    debug: Optional[Any] = None



KEYWORDS_DEFAULT = [
    "ux", "ui", "design", "designer", "product", "research", "figma",
    "sql", "python", "project", "management", "marketing", "data",
    "frontend", "react", "analyst"
]

def extract_pdf_text(upload: UploadFile) -> str:
   
    data = upload.file.read()
    bio = io.BytesIO(data)
    try:
        reader = PdfReader(bio)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return text
    except Exception:
       
        try:
            return data.decode("utf-8", errors="ignore")
        except Exception:
            return ""


def build_keywords_from_text(text: str, seed: List[str]) -> List[str]:
    if not text:
        return seed[:8]
    
    hits = []
    t_lower = text.lower()
    for w in seed:
        score = process.extractOne(w, [t_lower], score_cutoff=60)
        if score:
            hits.append(w)
    
    if not hits:
        hits = seed[:8]
    return list(dict.fromkeys(hits)) 



@app.get("/health")
def health():
    return {"ok": True}

@app.post("/api/search", response_model=JobSearchResponse)
async def api_search(payload: JobQuery):
    jobs, source, debug = await search_jobs(
        query=payload.query,
        location=payload.location,
        employment_type=payload.employment_type,
        limit=payload.limit
    )
   
    items = [JobItem(**j) for j in jobs][: payload.limit]
    return JobSearchResponse(count=len(items), results=items, source=source, debug=debug)


@app.post("/api/match_resume", response_model=JobSearchResponse)
async def api_match_resume(
    file: UploadFile = File(...),
    location: Optional[str] = Form(None),
    employment_type: Optional[str] = Form(None),
):
   
    text = extract_pdf_text(file)

   
    kws = build_keywords_from_text(text, KEYWORDS_DEFAULT)
    query = " ".join(kws)

    
    jobs, source, debug = await search_jobs(
        query=query,
        location=location,
        employment_type=employment_type,
        limit=10
    )

    items = [JobItem(**j) for j in jobs][:10]
    return JobSearchResponse(count=len(items), results=items, source=source, debug={"query": query, **(debug or {})})
