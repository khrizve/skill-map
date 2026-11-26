# SkillMap AI - Personalized Free Resource Learning Architect & AI Tutor

SkillMap AI is a full-stack AI learning platform built with **React (Vite + Tailwind CSS)** and **Python FastAPI**. Tell it any skill you want to learn (e.g. `Python`, `C++`, `React`, `Rust`), your level (`Beginner`, `Intermediate`, `Advanced`), and your timeframe (e.g. `7 days`), and it will:

1. **Analyze the Best Free Online Resources**: Discovers top-ranked free YouTube lectures (evaluated by view velocity and like ratios) alongside authoritative official documentation.
2. **Generate a Personalized Multi-Day Course Module**: Uses the **Google Gemini API** (`gemini-2.5-flash`) to structure a day-by-day syllabus with embedded video lectures, official doc links, and daily hands-on coding labs.
3. **Interactive Context-Aware AI Tutor**: Chat with an AI Tutor that knows your exact skill, level, and active day to get code examples, explanations, and interactive quizzes.
4. **User Authentication & Progress Persistence**: Full JWT login/registration system that saves your generated modules, completed days, completed resources, personal study notes, and tutor chat history.

---

## Quick Start

### 1. Backend Setup (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: copy .env.example to .env and add your GEMINI_API_KEY
# (You can also paste your Gemini API key directly in the Web UI!)
cp .env.example .env

uvicorn main:app --reload --port 8000
```

### 2. Frontend Setup (React + Vite)
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.
