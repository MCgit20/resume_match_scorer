"""
Resume Job Match Scorer - FastAPI Backend
Demonstrates practical prompt engineering with Groq API (llama-3.3-70b)
"""

import os
import io
import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from groq import Groq

# PDF / DOCX parsing
from pdfminer.high_level import extract_text as extract_pdf_text
from docx import Document

load_dotenv()

app = FastAPI(title="Resume Job Match Scorer", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files and frontend
static_path = Path(__file__).parent / "static"
static_path.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=static_path), name="static")

# ── Groq client ───────────────────────────────────────────────────────────────
def get_groq_client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "your_groq_api_key_here":
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not set in .env")
    return Groq(api_key=api_key)


# ── Text extraction helpers ────────────────────────────────────────────────────
def extract_text_from_pdf(file_bytes: bytes) -> str:
    return extract_pdf_text(io.BytesIO(file_bytes))


def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def extract_text_from_upload(file: UploadFile, file_bytes: bytes) -> str:
    filename = file.filename.lower()
    if filename.endswith(".pdf"):
        return extract_text_from_pdf(file_bytes)
    elif filename.endswith(".docx"):
        return extract_text_from_docx(file_bytes)
    elif filename.endswith(".txt"):
        return file_bytes.decode("utf-8", errors="ignore")
    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Please upload PDF, DOCX, or TXT."
        )


# ── Prompt Engineering ────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are an expert career coach and ATS (Applicant Tracking System) specialist 
with deep knowledge of resume optimization and job matching. 

Your analysis must be precise, actionable, and structured. Always return valid JSON only — 
no markdown, no prose outside the JSON structure.

When scoring, be calibrated:
- 90-100: Near-perfect match, nearly every requirement met
- 70-89: Strong match, most key requirements met  
- 50-69: Moderate match, some gaps but transferable skills exist
- 30-49: Weak match, significant gaps
- 0-29: Poor match, fundamental misalignment
"""

def build_analysis_prompt(resume_text: str, job_description: str) -> str:
    return f"""Analyze this resume against the job description and return a JSON object with EXACTLY this structure:

{{
  "match_score": <integer 0-100>,
  "score_rationale": "<2-3 sentence explanation of the score>",
  "strengths": [
    {{"title": "<strength title>", "detail": "<specific evidence from resume>"}}
  ],
  "gaps": [
    {{"title": "<gap title>", "severity": "critical|moderate|minor", "suggestion": "<how to address it>"}}
  ],
  "keyword_analysis": {{
    "found": ["<keyword found in both resume and JD>"],
    "missing": ["<important keyword in JD but missing from resume>"]
  }},
  "rewrite_suggestions": [
    {{
      "section": "<Resume Section>",
      "original": "<original bullet or phrase from resume (or describe what's missing)>",
      "rewritten": "<improved version tailored to this job>",
      "reasoning": "<why this change improves the match>"
    }}
  ],
  "ats_tips": ["<specific ATS optimization tip>"],
  "overall_recommendation": "<brief overall recommendation paragraph>"
}}

Provide exactly 3-5 strengths, 2-5 gaps, 3-5 rewrite suggestions, and 3 ATS tips.

--- RESUME ---
{resume_text[:4000]}

--- JOB DESCRIPTION ---
{job_description[:3000]}

Return ONLY the JSON object, no other text."""


# ── API Endpoints ─────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the frontend HTML"""
    html_path = Path(__file__).parent / "static" / "index.html"
    if html_path.exists():
        return HTMLResponse(content=html_path.read_text())
    return HTMLResponse(content="<h1>Resume Scorer API</h1><p>Frontend not found. Check /static/index.html</p>")


@app.post("/api/analyze")
async def analyze_resume(
    resume_file: UploadFile = File(...),
    job_description: str = Form(...),
):
    """
    Main endpoint: upload resume + paste job description → get match analysis
    Demonstrates prompt engineering: structured output, role prompting, chain-of-thought
    """
    if not job_description.strip():
        raise HTTPException(status_code=400, detail="Job description cannot be empty.")

    if len(job_description) < 50:
        raise HTTPException(status_code=400, detail="Job description seems too short. Please paste the full JD.")

    # Extract resume text
    file_bytes = await resume_file.read()
    if len(file_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    resume_text = extract_text_from_upload(resume_file, file_bytes)

    if len(resume_text.strip()) < 100:
        raise HTTPException(status_code=400, detail="Could not extract enough text from the resume. Try a different format.")

    # Call Groq with engineered prompt
    client = get_groq_client()

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",  # Fast, free, excellent for structured tasks
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_analysis_prompt(resume_text, job_description)},
            ],
            temperature=0.2,                  # Low temp = more consistent structured output
            max_tokens=4096,                  # Enough room to never truncate the JSON
            response_format={"type": "json_object"},  # Force JSON mode
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Groq API error: {str(e)}")

    raw_content = response.choices[0].message.content or ""

    # Clean up common Groq response artifacts before parsing
    cleaned = raw_content.strip()
    # Strip markdown code fences if present (```json ... ```)
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    # Check the response isn't empty or truncated
    if not cleaned:
        raise HTTPException(status_code=500, detail="Empty response from Groq. Please try again.")
    if not cleaned.endswith("}"):
        raise HTTPException(status_code=500, detail="Response was truncated. Please try again.")

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse AI response: {str(e)}")

    # Attach token usage for transparency
    result["_meta"] = {
        "model": response.model,
        "tokens_used": response.usage.total_tokens,
        "resume_chars": len(resume_text),
    }

    return JSONResponse(content=result)


@app.get("/api/health")
async def health_check():
    api_key = os.getenv("GROQ_API_KEY")
    return {
        "status": "ok",
        "groq_key_set": bool(api_key and api_key != "your_groq_api_key_here"),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)