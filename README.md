# Bahaana

**Say it. Do it. Prove it.** A voice buddy in Indian languages that helps you start and finish your tasks.

**Live app:** https://stop-procastination-bahanao.onrender.com/
**Track:** Stop Procrastinating (Sarvam Year-End Hackathon)

## Problem

Students and busy people put off studying, bills and calls. Reminders are easy to ignore, and ticking a box proves nothing.

## Solution

You say your task and time in your language. A pet buddy reminds you, and a task is ticked only after you show proof.

## Features

- Asks your gender and language, then gives you an animated buddy
- Takes tasks by voice or text, with a "from" and "to" time
- Day-wise to-do pages that you can swipe
- Reminds you at the start time and asks for proof at the end
- Says what proof each task needs. No proof, no tick
- Summary of completed and pending tasks

## How it works

Voice → Task → Reminder → Proof → Tick → Summary

## Sarvam products used

| Product          | Used for                                      |
| ---------------- | --------------------------------------------- |
| Saaras           | Speech to text                                |
| Sarvam 105B      | Finding the task, date, time and proof needed |
| Sarvam Prism     | Judging whether the proof is enough           |
| Sarvam Translate | Translating replies                           |
| Bulbul           | Speaking reminders and replies                |
| Document AI      | Reading photo proof and documents             |

## Tech stack

Python, FastAPI, HTML, CSS, JavaScript, deployed on Render.

## Project structure

    backend/    FastAPI server (app.py, requirements.txt)
    frontend/   installable web app
    Dockerfile  for deployment

## Run locally

    git clone <your-repo-url>
    cd <your-repo-folder>
    pip install -r backend/requirements.txt

Set your key, then start the server.

Windows PowerShell:

    $env:SARVAM_API_KEY="your_key"
    python -m uvicorn app:app --app-dir backend --port 8000

Mac or Linux:

    export SARVAM_API_KEY="your_key"
    uvicorn app:app --app-dir backend --port 8000

Open http://localhost:8000. Never commit your API key.

## Deploy

On Render, use the Dockerfile, or set:

- Build: `pip install -r backend/requirements.txt`
- Start: `uvicorn app:app --app-dir backend --host 0.0.0.0 --port $PORT`

## Environment variables

| Name             | Purpose                                   |
| ---------------- | ----------------------------------------- |
| `SARVAM_API_KEY` | Required                                  |
| `APP_CODE`       | Optional access code for the deployed app |

## Privacy

Voice and photos are sent to Sarvam for processing. Hide account details in payment screenshots, and never share OTPs or PINs.

## Limitations

- Keep the app open for reminders.
- One user per browser; no login.
- Recordings should be under 30 seconds.
- The free server may be slow on the first load.

## Next steps

- "I'm stuck" help with a 5-minute first step.
- Alerts when the app is closed, and a wake word.
