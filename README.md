# Bahaana
 
**Say it. Do it. Prove it.** A voice buddy in Indian languages that helps you start and finish your tasks.
 
Built for the Sarvam hackathon, track: Stop Procrastinating.
 
## The problem
Reminders are easy to ignore, and checkboxes are easy to tick without doing the work.
 
## What it does
- Asks your gender and language, then gives you an animated buddy.
- Takes tasks by voice or text, with a "from" and "to" time.
- Shows day-wise to-do pages that you can swipe.
- Says what proof each task needs. No proof, no tick.
- Reminds you at the start time and asks for proof at the end.
- Shows a summary of completed and pending tasks.
 
## How it works
Voice → Plan → Reminder → Proof → Tick → Summary
 
## Sarvam tools used
| Tool | Job |
|---|---|
| Saaras v4 | Speech to English text |
| Sarvam 105B | Finds tasks, dates, times and proof needed |
| Sarvam Prism | Judges whether the proof is enough |
| Sarvam Translate | Translates replies |
| Bulbul v3 | Speaks replies |
| Document AI | Reads photo proof |
 
## Tech
Python, FastAPI, HTML/CSS/JavaScript. Tasks are saved in the browser.
 
## Project structure
    backend/    FastAPI server (app.py, requirements.txt)
    frontend/   installable web app
    Dockerfile  for deployment
 
## Run it
Windows PowerShell, from this folder:
 
    python -m pip install -U -r backend\requirements.txt
    $env:SARVAM_API_KEY="your_key"
    python -m uvicorn app:app --app-dir backend --port 8000
 
Mac or Linux:
 
    pip install -U -r backend/requirements.txt
    export SARVAM_API_KEY="your_key"
    uvicorn app:app --app-dir backend --port 8000
 
Open http://localhost:8000. Never commit your API key.
 
## Deploy
Use the Dockerfile on a host such as Render. Set `SARVAM_API_KEY` and `APP_CODE` (an access password) as environment variables.
 
## Privacy
Voice and photos are sent to Sarvam for processing. Hide account details in payment screenshots, and never share OTPs or PINs.
 
## Current limits
- The app must stay open for reminders.
- One user per browser; no login.
- Recordings should be under 30 seconds.
 
## Next steps
- "I'm stuck" help with a 5-minute first step (the backend has a start on this; it is not on the screen yet).
- Alerts when the app is closed, and a wake word.
