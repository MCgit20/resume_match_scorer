# Resume Job Match Scorer

Upload a resume + paste a job description → get an AI-powered match score, gap analysis, and rewrite suggestions.

## Tech Stack
- **Backend**: Python, FastAPI, GROQ API (llama-3.3-70b-versatile)
- **Frontend**: Vanilla HTML/CSS/JS (served by FastAPI)
- **Resume parsing**: pdfminer.six (PDF), python-docx (DOCX)

## Prompt Engineering techniques used
1. **Role prompting** — System prompt establishes expertise as career coach + ATS specialist
2. **Structured output** — Forces JSON mode with a strict schema
3. **Temperature control** — Low temp (0.2) for consistent structured responses
4. **Context trimming** — Resume and JD are truncated to fit context efficiently
5. **Calibrated scoring rubric** — Score bands defined in prompt to reduce hallucination

## Setup

### 1. Add your OpenAI API key
Edit `.env`:
```
GROQ_API_KEY=gsk_xxxx...your-key-here...
```

### 2. Install & run
```bash
chmod +x start.sh
./start.sh
```

Or manually:
```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

### 3. Open the app
Visit: http://localhost:8000/

## Usage
1. Upload your resume (PDF, DOCX, or TXT)
2. Paste the job description
3. Click "Analyze Match"
4. Review your score, gaps, keywords, and rewrite suggestions

## API Endpoints
- `POST /api/analyze` — Main analysis endpoint
- `GET /api/health` — Health check
- `GET /` — Frontend UI

## Project Structure
```
resume_matcher/
├── main.py           # FastAPI app + GROQ integration
├── requirements.txt  # Dependencies
├── .env              # API key (keep secret, never commit)
├── start.sh          # Convenience start script
└── static/
    └── index.html    # Frontend UI
```