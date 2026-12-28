import base64, hashlib, io, json, os, re, secrets, sqlite3, threading, time, uuid
from datetime import datetime, timedelta, timezone
import httpx
from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sarvamai import SarvamAI

# Load a project-local environment file only if it exists. Environment variables
# set in the terminal take precedence.
def load_project_env():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for path in (os.path.join(base, ".env"), os.path.join(base, "backend", ".env")):
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as env_file:
                for line in env_file:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key and key not in os.environ:
                        os.environ[key] = value
        except OSError:
            pass

load_project_env()
SARVAM_KEY = os.environ.get("SARVAM_API_KEY")
client = SarvamAI(api_subscription_key=SARVAM_KEY) if SARVAM_KEY else None
app = FastAPI()
CODE = os.environ.get("APP_CODE", "")

@app.middleware("http")
async def lock(request, call_next):
    path = request.url.path
    # Webhook uses its own CALL_WEBHOOK_SECRET validation rather than APP_CODE.
    if path == "/calls/webhook":
        return await call_next(request)
    # Every API call (POST, /patterns, or /calls/*) is protected by APP_CODE when set.
    if CODE and (request.method == "POST" or path == "/patterns" or path.startswith("/calls/")):
        if request.headers.get("x-code", "") != CODE:
            return JSONResponse({"detail": "Wrong access code"}, status_code=401)
    return await call_next(request)
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saathi.db")
db_lock = threading.Lock()
db = sqlite3.connect(DB_PATH, check_same_thread=False)
with db_lock:
    db.execute("CREATE TABLE IF NOT EXISTS reasons(task TEXT, reason TEXT)")
    db.execute(
        "CREATE TABLE IF NOT EXISTS call_users("
        "user_id TEXT PRIMARY KEY, phone TEXT, verified INTEGER DEFAULT 0, "
        "consent INTEGER DEFAULT 0, enabled INTEGER DEFAULT 0, "
        "lang TEXT DEFAULT 'en-IN', updated_at TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS call_otps("
        "user_id TEXT PRIMARY KEY, phone TEXT, otp_hash TEXT, "
        "expires_at REAL, attempts INTEGER DEFAULT 0)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS scheduled_calls("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, task_id TEXT, "
        "task TEXT, proof TEXT, call_date TEXT, call_time TEXT, call_at_epoch REAL, "
        "lang TEXT, status TEXT, attempts INTEGER DEFAULT 0, next_try_epoch REAL, "
        "sarvam_call_id TEXT, last_error TEXT, UNIQUE(user_id, task_id))"
    )
    db.commit()
VOICE = "en hi bn ta te kn ml mr gu pa od ur".split()
SPEAKERS = {
    "en-IN": ("priya", "shalini_en_companion", "shubh"),
    "hi-IN": ("priya_hi_recovery", "roopa_hi_companion", "priya"),
    "bn-IN": ("roopa_bn_conversational", "priya"),
    "ta-IN": ("priya", "gokul_ta_narration", "vijay_ta_narration"),
    "te-IN": ("kavitha_te_conversation", "kavitha_te_narration", "priya"),
    "kn-IN": ("chaitra_kn_conversation", "chaitra_kn_narration", "suchitra_kn_narration", "priya"),
    "ml-IN": ("ishita", "priya"),
    "mr-IN": ("ishita_mr_conversational", "mrunal_mr_narration", "priya"),
    "gu-IN": ("pooja_gu_conversational", "pooja_gu_customer", "priya"),
    "pa-IN": ("harpreet_pa_narration", "anand_pa_conversation", "priya"),
    "od-IN": ("priya", "ishita"),
}
MALE_SPEAKERS = {
    "en-IN": ("shubh_en_narration", "shubh", "dev_en_conversational"),
    "hi-IN": ("aayan_hi_conversational", "shubh_hi_customer", "shubh"),
    "bn-IN": ("arnab_bn_conversation", "bimal_bn_suspense", "shubh"),
    "ta-IN": ("gokul_ta_narration", "vijay_ta_narration", "shubh"),
    "te-IN": ("tarun_te_narration", "shubh"),
    "kn-IN": ("chetan_kn_conversation", "shubh"),
    "ml-IN": ("shubh", "aditya"),
    "mr-IN": ("nilesh_mr_conversation", "soham_mr_narration", "shubh"),
    "gu-IN": ("bhavik_gu_conversation", "shubh"),
    "pa-IN": ("anand_pa_conversation", "jaspal_pa_banking", "shubh"),
    "od-IN": ("shubh", "aditya"),
}
REASONS = {"busy": "Busy with other work", "confused": "Confused or stuck", "big": "Task feels too big",
           "mood": "Not in the mood", "sick": "Sick or emergency"}

def _sarvam_http_error(exc, label):
    message = str(exc)
    low = message.lower()
    if "403" in message or "invalid_api_key" in low:
        return HTTPException(401, "Sarvam rejected the API key. Check SARVAM_API_KEY.")
    if "429" in message:
        return HTTPException(429, f"Sarvam {label} quota exceeded. Try again later.")
    if "503" in message:
        return HTTPException(503, f"Sarvam {label} is temporarily unavailable.")
    return HTTPException(502, f"Sarvam {label} failed: {message}")

def llm(system, user):
    if client is None:
        raise HTTPException(503, "Sarvam API key is not configured")
    try:
        r = client.chat.completions(model="sarvam-105b", reasoning_effort=None, messages=[
            {"role": "system", "content": "You are Bahana, a kind study and task companion. Never scold or shame. "
             "Reply in simple English, no markdown. " + system}, {"role": "user", "content": user}])
        return r.choices[0].message.content.strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise _sarvam_http_error(exc, "chat")

def pick(state, question, options):
    if client is None:
        raise HTTPException(503, "Sarvam API key is not configured")
    try:
        a = client.decisions.create(model="sarvam-prism", state=state, questions={
            "q": {"type": "choice", "instructions": question, "criteria": options}}).answers["q"]
        return a.choice
    except HTTPException:
        raise
    except Exception as exc:
        raise _sarvam_http_error(exc, "decision")

class Text(BaseModel):
    text: str
    task: str = ""
    extra: str = ""
    speaker: str = ""
    localized: bool = False

@app.post("/plan")
def plan(x: Text):
    language = x.extra or "en-IN"
    out = llm('Respond in the selected language: ' + language + '. Return only a JSON list: [{"task":str,"time":"HH:MM" or "","minutes":int,'
              '"proof":str,"type":"study"|"bill"|"call"|"other"}]. 24-hour time. Never invent a time. '
              '"proof" is what the user says they will show or do to prove the task is done. Use "" if not said. '
              'If the task is a break (the user says break in any language), set "proof" to "" and "type" to "break". '
              'A break never needs proof. If the text only asks about pending tasks or says to keep tasks pending, and gives no new task, return [].', x.text)
    start, end = out.find("["), out.rfind("]")
    if start < 0 or end < start:
        return []
    try:
        items = json.loads(out[start:end + 1])
    except (ValueError, json.JSONDecodeError):
        return []
    if not isinstance(items, list):
        return []
    for it in items:
        if not isinstance(it, dict):
            continue
        if it.get("type") == "break" or "break" in str(it.get("task", "")).lower():
            it["proof"] = ""
            it["type"] = "break"
    return [it for it in items if isinstance(it, dict)]

@app.post("/cannot")
def cannot(x: Text):
    key = pick(f"Task: {x.task}\nReason: {x.text}", "Why can they not do it now?", REASONS)
    with db_lock:
        db.execute("INSERT INTO reasons VALUES(?,?)", (x.task, key))
        db.commit()
    fixed = {"busy": "Okay, it stays pending for today. What new time works?",
             "mood": "Is this a real reason? Try just 2 minutes with me.",
             "sick": "Take care. I will move it, no pushing. Choose a new time when you are ready."}
    reply = fixed.get(key) or llm("Explain the task or break it into small steps." if key == "confused"
                                  else "Give only a 2-minute first step.", f"Task: {x.task}\n{x.text}")
    return {"reason": key, "reply": reply}

@app.post("/question")
def question(x: Text):
    return {"reply": llm("Ask ONE short follow-up question testing understanding.",
                         f"Task: {x.task}\nStudent explained: {x.text}\nPage: {x.extra}")}

@app.post("/check")
def check(x: Text):
    state = f"Task: {x.task}\nExpected proof: {x.extra or 'not set'}\nProof given by the user: {x.text}"
    mark = pick(state, "Does the proof given match the SAME topic as the task, and does it show the task was really done or the topic was understood correctly?",
                {"clear": "The proof is about the same topic as the task AND shows the task was done or the topic was understood correctly. For an explanation, the main facts are correct and fit the task topic. A wrong topic, unrelated notes, a document for another subject, or random words is NEVER clear.",
                 "partly": "The proof is about the same topic as the task but is vague, too short, or has one small mistake. It needs one small follow-up question.",
                 "no": "The proof is about a different topic than the task, is unrelated, is random text, has no readable content, is empty, or gives no evidence that the task was done. If the task asks to study a topic and the proof explains a different topic, choose no."})
    reply = llm("You are a strict but kind teacher checking a student's proof for a task. "
                "The proof can be a document or an explanation of the topic in the student's own words. "
                "First check if the proof is about the SAME topic as the task. If it explains a different topic or is unrelated, the verdict is no. "
                "If it is about a document, check if the document content matches the task topic. "
                "Reply in 1 or 2 short sentences, simple English, no markdown. "
                "If clear: praise the student and say the task is ticked. "
                "If partly: say what is missing or wrong and ask one small question about the topic. "
                "If no: say that the proof is not about this task or topic, and what proof is needed.", f"{state}\nVerdict: {mark}")
    return {"mark": mark, "reply": reply}

@app.post("/intent")
def intent(x: Text):
    language = x.extra or "en-IN"
    reply = llm(
        "Reply in the selected language: " + language + ". You are Bahana, a kind productivity companion. Understand greetings, task requests, reminders, excuses, procrastination, completion updates, stuck/help requests, and progress questions. Give one short helpful response, no markdown.",
        f"Selected language: {language}\nUser said: {x.text}",
    )
    return {"reply": reply, "language": language}

@app.post("/help")
def help_(x: Text):
    prompt = {"call": "Prepare 4 short lines to say on this call, then invite them to rehearse.",
              "study": "Make 3 quick questions. Suggest 20 minutes study, 5 minutes break.",
              "bill": "State the amount and due date if present. The user pays themselves. Never ask for OTP or PIN."}
    return {"reply": llm(prompt.get(x.extra, "Give a short if-then plan."), f"Task: {x.task}\n{x.text}")}

def _fallback_tip(problem: str):
    low = (problem or "").lower()
    if any(k in low for k in ("overwhelm", "big", "scary", "anxious", "anxiety", "panic", "too much", "stress", "stressed", "nervous")):
        return "overwhelmed", "Take one slow breath. You don't have to finish everything right now—just shrink it to a 2-minute first step, like opening the page and writing one line."
    if any(k in low for k in ("tired", "sleepy", "exhaust", "low energy", "fatigue", "headache", "drained", "weak")):
        return "tired", "Low energy is a real signal, not laziness. Drink a glass of water, stretch for 60 seconds, and try just 5 gentle minutes—or take a short planned rest."
    if any(k in low for k in ("distract", "phone", "reel", "instagram", "youtube", "scroll", "focus", "concentrate")):
        return "distracted", "Put your phone across the room or face-down on Do Not Disturb for just 15 minutes. Keep only one tab or notebook open and start a tiny 5-minute sprint."
    if any(k in low for k in ("confus", "stuck", "hard", "difficult", "don't understand", "doubt", "lost", "tough")):
        return "confused", "Being stuck means you hit a real puzzle, not that you failed. Write down the exact one question blocking you and spend 5 minutes checking just one example."
    if any(k in low for k in ("bore", "mood", "lazy", "unmotivat", "don't feel", "procrastinat", "later", "kal se")):
        return "bored", "Motivation usually shows up after you start, not before. Make a deal with yourself for just 5 minutes—once the timer starts, resistance drops fast."
    if any(k in low for k in ("guilt", "sad", "bad", "failed", "behind", "late", "missed", "regret", "hopeless")):
        return "guilty", "Drop yesterday's guilt—it only makes starting harder. Pick one tiny 5-minute win right now so you rebuild momentum gently."
    return "stuck", "Start with the 5-minute rule: pick one tiny action you can finish in 5 minutes and decide your proof before you begin."

@app.post("/tip")
def tip(x: Text):
    problem = (x.text or "").strip()
    if not problem:
        raise HTTPException(400, "Tell me how you feel or what problem you're facing.")
    language = x.extra or "en-IN"
    task_ctx = (x.task or "").strip()
    emotion, fallback_text = _fallback_tip(problem)
    if client is None:
        return {"emotion": emotion, "tip": fallback_text, "language": language, "fallback": True}
    try:
        sys_prompt = (
            f"Reply in the selected language ({language}) using its native script when non-English. "
            "The user is sharing an emotion or problem causing procrastination. "
            "Acknowledge their feeling warmly in one short phrase, then give ONE practical anti-procrastination tip "
            "and ONE tiny 2-to-5-minute first step. Keep the entire reply to 2 or 3 short sentences, under 55 words, "
            "plain text, no markdown, never scold."
        )
        user_prompt = f"Emotion or problem: {problem}" + (f"\nCurrent pending task: {task_ctx}" if task_ctx else "")
        reply = llm(sys_prompt, user_prompt)
        return {"emotion": emotion, "tip": reply, "language": language, "fallback": False}
    except HTTPException:
        return {"emotion": emotion, "tip": fallback_text, "language": language, "fallback": True}

@app.post("/reason")
def log_reason(x: Text):
    label_map = {
        "too big": "big",
        "confused": "confused",
        "bored": "mood",
        "distracted": "busy",
        "tired": "sick",
    }
    raw = (x.text or "").strip().lower()
    key = raw if raw in REASONS else label_map.get(raw, "busy")
    with db_lock:
        db.execute("INSERT INTO reasons VALUES(?,?)", ((x.task or "Task")[:200], key))
        db.commit()
    return {"ok": True, "reason": key}

@app.get("/patterns")
def patterns():
    with db_lock:
        rows = db.execute("SELECT reason, COUNT(*) FROM reasons GROUP BY reason ORDER BY 2 DESC").fetchall()
    return {"reply": "Most common blocker: " + REASONS[rows[0][0]] if rows else "No blockers yet."}

def _is_mostly_native(s: str) -> bool:
    ascii_letters = sum(1 for c in s if c.isascii() and c.isalpha())
    non_ascii_letters = sum(1 for c in s if (not c.isascii()) and c.isalpha())
    return non_ascii_letters > 0 and non_ascii_letters >= ascii_letters

@app.post("/say")
def say(x: Text):
    if client is None:
        return {"text": x.text, "audio": None, "error": "sarvam_key_missing"}
    lang, text = x.extra, x.text
    ascii_letters = sum(1 for c in text if c.isascii() and c.isalpha())
    non_ascii_letters = sum(1 for c in text if (not c.isascii()) and c.isalpha())
    if lang != "en-IN" and not x.localized and ascii_letters > non_ascii_letters:
        translated = ""
        for model_name in ("sarvam-translate:v1", "mayura:v1"):
            try:
                kwargs = {
                    "input": text[:2000],
                    "source_language_code": "en-IN",
                    "target_language_code": lang,
                    "model": model_name,
                }
                if model_name == "sarvam-translate:v1":
                    kwargs["output_script"] = "fully-native"
                cand = (client.text.translate(**kwargs).translated_text or "").strip()
                if cand and _is_mostly_native(cand):
                    translated = cand
                    break
            except Exception:
                continue
        if not translated:
            try:
                cand = llm(
                    f"Translate this into natural {lang} written strictly in its native script. "
                    "Return only the translation, no English, no markdown.",
                    text[:1000],
                )
                if cand and _is_mostly_native(cand):
                    translated = cand
            except Exception:
                pass
        if translated:
            text = translated
    audio = None
    if lang in SPEAKERS:
        if x.speaker == "shubh":
            speakers = MALE_SPEAKERS.get(lang, ()) + SPEAKERS[lang]
        elif not x.speaker or x.speaker == "priya":
            speakers = SPEAKERS[lang]
        else:
            requested = x.speaker if x.speaker in SPEAKERS[lang] else None
            speakers = (requested,) + SPEAKERS[lang] if requested else SPEAKERS[lang]
        last_error = None
        for sp in dict.fromkeys(speakers):
            try:
                response = client.text_to_speech.convert(text=text[:2500], language_code=lang, speaker=sp,
                                                         model="bulbul:v3", output_audio_codec="wav")
                if getattr(response, "audios", None):
                    audio = response.audios[0]
                    break
            except Exception as exc:
                last_error = exc
        if audio is None:
            message=str(last_error or "TTS unavailable")
            low=message.lower()
            if "403" in message or "invalid_api_key" in low:
                raise HTTPException(401, "Sarvam rejected the API key. Check SARVAM_API_KEY.")
            if "429" in message:
                raise HTTPException(429, "Sarvam TTS quota exceeded. Try again later.")
            if "503" in message:
                raise HTTPException(503, "Sarvam TTS is temporarily unavailable.")
            raise HTTPException(502, f"Bulbul voice generation failed: {message}")
    else:
        return {"text": text, "audio": None, "language": lang, "error": "server_tts_unsupported"}
    return {"text": text, "audio": audio, "language": lang, "error": None}

@app.get("/health")
def health():
    # Reload-safe health response; the key value is never returned.
    if not SARVAM_KEY:
        return {"status":"missing_key","sarvam_key_configured":False}
    return {"status":"ok","sarvam_key_configured":True}

@app.post("/listen")
def listen(file: UploadFile, lang: str = "en-IN"):
    if client is None:
        raise HTTPException(503, "Sarvam API key is not configured")
    raw = file.file.read()
    if not raw:
        raise HTTPException(400, "Empty audio recording")
    if len(raw) < 1024:
        raise HTTPException(400, "Recording is too short or empty")
    f = io.BytesIO(raw)
    f.name = file.filename or "voice.webm"
    supported = {"unknown", "hi-IN", "bn-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN", "en-IN", "gu-IN", "as-IN", "ur-IN"}
    language_code = lang if lang in supported else "unknown"
    filename = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()
    if filename.endswith(".wav") or "wav" in content_type:
        codec = "wav"
    elif filename.endswith(".mp4") or "mp4" in content_type:
        codec = "mp4"
    elif filename.endswith(".m4a") or "m4a" in content_type:
        codec = "x-m4a"
    elif "opus" in content_type:
        codec = "opus"
    else:
        codec = "webm"
    try:
        result = client.speech_to_text.transcribe(
            file=f,
            model="saaras:v4",
            mode="transcribe",
            language_code=language_code,
            input_audio_codec=codec,
        )
        return {"text": (getattr(result, "transcript", "") or "").strip(), "language": language_code}
    except Exception as exc:
        message=str(exc)
        low=message.lower()
        if "403" in message or "invalid_api_key" in low:
            raise HTTPException(401, "Sarvam rejected the API key. Check SARVAM_API_KEY.")
        if "429" in message:
            raise HTTPException(429, "Sarvam speech quota exceeded. Try again later.")
        if "400" in message:
            raise HTTPException(400, "Sarvam could not process this audio format or language.")
        if "503" in message:
            raise HTTPException(503, "Sarvam speech recognition is temporarily unavailable.")
        raise HTTPException(502, f"Speech transcription failed: {exc}")

def _doc_text(node, out):
    if isinstance(node, dict):
        t = node.get("text")
        if isinstance(t, str) and t.strip():
            out.append(t.strip())
        for k, v in node.items():
            if k != "text":
                _doc_text(v, out)
    elif isinstance(node, list):
        for v in node:
            _doc_text(v, out)


@app.post("/read")
def read(file: UploadFile, lang: str = "en-IN"):
    if client is None:
        raise HTTPException(503, "Sarvam API key is not configured")
    raw = file.file.read()
    if (file.filename or "").lower().endswith(".txt"):
        return {"text": raw.decode("utf-8", "ignore")[:6000]}
    try:
        # Sarvam Document Parse (Sarvam Vision): OCR the PDF or photo and keep the text blocks.
        job = client.doc_ai.parse(file=[(file.filename, raw, file.content_type)],
                                  idempotency_key=str(uuid.uuid4()),
                                  language=lang, output_format="md")
        status = "running"
        for _ in range(45):
            status = str(client.doc_ai.get_status(job.job_id).status).lower()
            if status not in ("pending", "running", "accepted"):
                break
            time.sleep(1.5)
        if "completed" not in status:
            raise HTTPException(502, "Could not read the document")
        res = client.doc_ai.get_results(job.job_id)
        data = res.model_dump() if hasattr(res, "model_dump") else json.loads(res.json())
        out = []
        _doc_text(data, out)
        text = "\n".join(out).strip()
        if not text:
            raise HTTPException(422, "No readable text found in the document")
        return {"text": text[:6000]}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, f"Document reading failed: {exc}")

class Chat(BaseModel):
    name: str
    habit: str
    history: list  # [{"role": "user", "content": "..."}]

@app.post("/checkin")
def checkin(c: Chat):
    if client is None:
        raise HTTPException(503, "Sarvam API key is not configured")
    path = os.path.join(os.path.dirname(__file__), "coach.txt")
    with open(path, encoding="utf-8") as f:
        prompt = f.read().replace("{name}", c.name).replace("{habit}", c.habit)
    start = [{"role": "user", "content": "(The call has connected.)"}]
    r = client.chat.completions(model="sarvam-105b", reasoning_effort=None,
        messages=[{"role": "system", "content": prompt}] + start + c.history)
    return {"reply": r.choices[0].message.content}

# ---------- Outbound Phone Call Reminders (Sarvam Voice Agents / Samvaad) ----------
IST = timezone(timedelta(hours=5, minutes=30))
RETRY_DELAY_SEC = 300
QUIET_START_HOUR = 21  # 9:00 PM IST
QUIET_END_HOUR = 8     # 8:00 AM IST
SAMVAAD_LANGS = {
    "en-IN", "hi-IN", "bn-IN", "ta-IN", "te-IN",
    "kn-IN", "ml-IN", "mr-IN", "gu-IN", "pa-IN", "od-IN", "as-IN",
}

def _normalize_phone(phone: str) -> str:
    raw = re.sub(r"[\s\-()]+", "", str(phone or "").strip())
    if re.fullmatch(r"[6-9]\d{9}", raw):
        raw = "+91" + raw
    elif re.fullmatch(r"91[6-9]\d{9}", raw):
        raw = "+" + raw
    if not re.fullmatch(r"\+\d{10,15}", raw):
        return ""
    return raw

def _allowed_numbers() -> set:
    raw = os.environ.get("CALL_ALLOWED_NUMBERS", "")
    out = set()
    for part in raw.split(","):
        n = _normalize_phone(part)
        if n:
            out.add(n)
    return out

def _is_quiet_hours_ist(dt_ist: datetime) -> bool:
    return dt_ist.hour >= QUIET_START_HOUR or dt_ist.hour < QUIET_END_HOUR

def _parse_ist_epoch(date_str: str, time_str: str):
    try:
        dt = datetime.strptime(f"{date_str.strip()} {time_str.strip()}", "%Y-%m-%d %H:%M").replace(tzinfo=IST)
        return dt.timestamp(), dt
    except ValueError:
        return None, None

def _samvaad_config():
    api_key = os.environ.get("SARVAM_AGENTS_API_KEY") or os.environ.get("SARVAM_API_KEY") or ""
    org_id = os.environ.get("SARVAM_ORG_ID", "").strip()
    workspace_id = os.environ.get("SARVAM_WORKSPACE_ID", "").strip()
    app_id = os.environ.get("SARVAM_AGENT_APP_ID", "").strip()
    try:
        app_version = int(os.environ.get("SARVAM_AGENT_APP_VERSION", "1") or 1)
    except ValueError:
        app_version = 1
    connection_id = os.environ.get("SARVAM_CONNECTION_ID", "").strip()
    agent_phone = _normalize_phone(os.environ.get("SARVAM_AGENT_PHONE_NUMBER", ""))
    public_url = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    ready = all([api_key, org_id, workspace_id, app_id, connection_id, agent_phone])
    return {
        "api_key": api_key,
        "org_id": org_id,
        "workspace_id": workspace_id,
        "app_id": app_id,
        "app_version": app_version,
        "connection_id": connection_id,
        "agent_phone": agent_phone,
        "public_url": public_url,
        "ready": ready,
    }

def _hash_otp(user_id: str, phone: str, otp: str) -> str:
    salt = os.environ.get("CALL_OTP_SALT", "bahana-otp-salt")
    return hashlib.sha256(f"{salt}:{user_id}:{phone}:{otp}".encode("utf-8")).hexdigest()

def _trigger_sarvam_outbound(phone: str, task_name: str, lang_code: str, task_id: str, user_id: str):
    cfg = _samvaad_config()
    if not cfg["ready"]:
        return False, None, "Sarvam Voice Agent env vars not configured"
    call_lang = lang_code if lang_code in SAMVAAD_LANGS else "hi-IN"
    url = (
        f"https://apps.sarvam.ai/api/outbounds/v1/orgs/"
        f"{cfg['org_id']}/workspaces/{cfg['workspace_id']}/outbounds"
    )
    payload = {
        "app_config": {
            "app_id": cfg["app_id"],
            "app_version": cfg["app_version"],
            "connection_config": {
                "connection_id": cfg["connection_id"],
                "agent_phone_number": cfg["agent_phone"],
            },
            "initial_variables": {
                "agent_name": "Coco",
                "task_name": task_name[:120],
                "language": call_lang,
                "max_words_per_turn": "30",
                "instructions": (
                    "Greet the user as Coco, name the task, and ask Have you started? "
                    "If not, ask why and give one 5-minute step. "
                    "Keep each turn under 30 words. Never tick the task; proof is needed in the app."
                ),
            },
        },
        "user_config": {
            "user_phone_number": phone,
        },
    }
    if cfg["public_url"]:
        webhook_url = f"{cfg['public_url']}/calls/webhook"
        secret = os.environ.get("CALL_WEBHOOK_SECRET", "").strip()
        if secret:
            webhook_url += f"?secret={secret}"
        payload["webhook_config"] = {
            "url": webhook_url,
            "metadata": {"user_id": user_id, "task_id": task_id},
        }
    headers = {
        "X-API-Key": cfg["api_key"],
        "Content-Type": "application/json",
    }
    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=20.0)
        if 200 <= resp.status_code < 300:
            data = {}
            try:
                data = resp.json()
            except ValueError:
                pass
            call_id = str(data.get("id") or data.get("call_id") or data.get("outbound_id") or "")
            return True, call_id, ""
        return False, None, f"Sarvam outbound HTTP {resp.status_code}: {resp.text[:240]}"
    except Exception as exc:
        return False, None, f"Sarvam outbound request failed: {exc}"

def _process_due_calls(now_epoch: float = None):
    if now_epoch is None:
        now_epoch = time.time()
    now_ist = datetime.fromtimestamp(now_epoch, tz=IST)
    if _is_quiet_hours_ist(now_ist):
        return 0
    allowed = _allowed_numbers()
    due_rows = []
    with db_lock:
        rows = db.execute(
            "SELECT sc.id, sc.user_id, sc.task_id, sc.task, sc.lang, sc.attempts, cu.phone "
            "FROM scheduled_calls sc "
            "JOIN call_users cu ON sc.user_id = cu.user_id "
            "WHERE sc.status IN ('scheduled', 'retry_scheduled') "
            "AND sc.next_try_epoch <= ? "
            "AND sc.attempts < 2 "
            "AND cu.verified = 1 AND cu.consent = 1 AND cu.enabled = 1 "
            "LIMIT 20",
            (now_epoch,),
        ).fetchall()
        for row in rows:
            cid, user_id, task_id, task, call_lang, attempts, phone = row
            if phone not in allowed:
                db.execute(
                    "UPDATE scheduled_calls SET status='blocked', last_error=? WHERE id=?",
                    ("Number not in CALL_ALLOWED_NUMBERS", cid),
                )
                continue
            new_attempts = attempts + 1
            db.execute(
                "UPDATE scheduled_calls SET status='calling', attempts=? WHERE id=?",
                (new_attempts, cid),
            )
            due_rows.append((cid, user_id, task_id, task, call_lang, new_attempts, phone))
        db.commit()

    processed = 0
    for cid, user_id, task_id, task, call_lang, new_attempts, phone in due_rows:
        processed += 1
        ok, call_id, err = _trigger_sarvam_outbound(phone, task, call_lang, task_id, user_id)
        with db_lock:
            if ok:
                db.execute(
                    "UPDATE scheduled_calls SET status='completed', sarvam_call_id=?, last_error='' WHERE id=?",
                    (call_id or "", cid),
                )
            elif new_attempts < 2:
                retry_epoch = now_epoch + RETRY_DELAY_SEC
                retry_ist = datetime.fromtimestamp(retry_epoch, tz=IST)
                if _is_quiet_hours_ist(retry_ist):
                    db.execute(
                        "UPDATE scheduled_calls SET status='quiet_skipped', last_error=? WHERE id=?",
                        (err[:240], cid),
                    )
                else:
                    db.execute(
                        "UPDATE scheduled_calls SET status='retry_scheduled', next_try_epoch=?, last_error=? WHERE id=?",
                        (retry_epoch, err[:240], cid),
                    )
            else:
                db.execute(
                    "UPDATE scheduled_calls SET status='failed', last_error=? WHERE id=?",
                    (err[:240], cid),
                )
            db.commit()
    return processed

_scheduler_started = False
def _scheduler_loop():
    while True:
        try:
            _process_due_calls()
        except Exception:
            pass
        time.sleep(15)

@app.on_event("startup")
def start_call_scheduler():
    global _scheduler_started
    if not _scheduler_started:
        _scheduler_started = True
        threading.Thread(target=_scheduler_loop, daemon=True).start()

class CallOtpRequest(BaseModel):
    user_id: str
    phone: str
    consent: bool = False
    lang: str = "en-IN"

class CallOtpVerify(BaseModel):
    user_id: str
    phone: str
    otp: str
    lang: str = "en-IN"

class CallUserReq(BaseModel):
    user_id: str

class CallTaskItem(BaseModel):
    id: str
    task: str
    proof: str = ""
    date: str
    start: str = ""
    done: bool = False

class CallTasksSync(BaseModel):
    user_id: str
    lang: str = "en-IN"
    tasks: list[CallTaskItem] = []
    synced_date: str = ""

class CallTaskCancel(BaseModel):
    user_id: str
    task_id: str

class CallTestReq(BaseModel):
    user_id: str
    task: str = "Quick check-in test"

@app.get("/calls/settings")
def get_call_settings(user_id: str):
    uid = (user_id or "").strip()[:100]
    if not uid:
        raise HTTPException(400, "user_id is required")
    with db_lock:
        row = db.execute(
            "SELECT phone, verified, consent, enabled, lang FROM call_users WHERE user_id=?",
            (uid,),
        ).fetchone()
        cnt = db.execute(
            "SELECT COUNT(*) FROM scheduled_calls WHERE user_id=? AND status IN ('scheduled','retry_scheduled')",
            (uid,),
        ).fetchone()[0]
    cfg = _samvaad_config()
    now_ist = datetime.now(IST)
    return {
        "phone": row[0] if row else "",
        "verified": bool(row[1]) if row else False,
        "consent": bool(row[2]) if row else False,
        "enabled": bool(row[3]) if row else False,
        "lang": row[4] if row else "en-IN",
        "configured": cfg["ready"],
        "allowlist_configured": bool(_allowed_numbers()),
        "quiet_hours_ist": _is_quiet_hours_ist(now_ist),
        "scheduled_count": cnt,
    }

@app.post("/calls/otp/request")
def request_call_otp(req: CallOtpRequest):
    uid = (req.user_id or "").strip()[:100]
    if not uid:
        raise HTTPException(400, "user_id is required")
    if not req.consent:
        raise HTTPException(400, "Please tick the consent box before verifying your number.")
    phone = _normalize_phone(req.phone)
    if not phone:
        raise HTTPException(400, "Enter a valid phone number (for example +919876543210).")
    allowed = _allowed_numbers()
    if phone not in allowed:
        raise HTTPException(403, "This phone number is not allowed for the demo. Add it to CALL_ALLOWED_NUMBERS on the server.")
    otp = str(secrets.randbelow(900000) + 100000)
    otp_hash = _hash_otp(uid, phone, otp)
    expires_at = time.time() + 600
    with db_lock:
        db.execute(
            "INSERT OR REPLACE INTO call_otps(user_id, phone, otp_hash, expires_at, attempts) VALUES(?,?,?,?,0)",
            (uid, phone, otp_hash, expires_at),
        )
        db.execute(
            "INSERT OR REPLACE INTO call_users(user_id, phone, verified, consent, enabled, lang, updated_at) "
            "VALUES(?,?,0,1,0,?,?)",
            (uid, phone, req.lang or "en-IN", datetime.now(IST).isoformat()),
        )
        db.commit()
    sms_url = os.environ.get("OTP_SMS_WEBHOOK_URL", "").strip()
    if sms_url:
        try:
            r = httpx.post(
                sms_url,
                json={"phone": phone, "otp": otp, "message": f"Your Bahaana reminder verification code is {otp}."},
                timeout=10.0,
            )
            if r.status_code >= 300:
                raise HTTPException(502, "Could not send OTP SMS.")
            return {"ok": True, "phone": phone, "message": "OTP sent to your phone."}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(502, "Could not send OTP SMS.")
    # Demo fallback when no SMS provider webhook is configured.
    demo_mode = os.environ.get("CALL_DEMO_OTP", "1") == "1"
    print(f"[Bahaana Demo OTP] user={uid} phone={phone} otp={otp}")
    resp = {"ok": True, "phone": phone, "message": "OTP generated (demo mode). Enter it below to verify."}
    if demo_mode:
        resp["demo_otp"] = otp
    return resp

@app.post("/calls/otp/verify")
def verify_call_otp(req: CallOtpVerify):
    uid = (req.user_id or "").strip()[:100]
    phone = _normalize_phone(req.phone)
    otp = re.sub(r"\D+", "", req.otp or "")
    if not uid or not phone or len(otp) != 6:
        raise HTTPException(400, "Enter the 6-digit OTP code.")
    if phone not in _allowed_numbers():
        raise HTTPException(403, "This phone number is not allowed for the demo.")
    with db_lock:
        row = db.execute(
            "SELECT phone, otp_hash, expires_at, attempts FROM call_otps WHERE user_id=?",
            (uid,),
        ).fetchone()
        if not row:
            raise HTTPException(400, "Request an OTP first.")
        saved_phone, saved_hash, expires_at, attempts = row
        if saved_phone != phone:
            raise HTTPException(400, "Phone number does not match the OTP request.")
        if time.time() > expires_at:
            db.execute("DELETE FROM call_otps WHERE user_id=?", (uid,))
            db.commit()
            raise HTTPException(400, "OTP expired. Please request a new one.")
        if attempts >= 5:
            db.execute("DELETE FROM call_otps WHERE user_id=?", (uid,))
            db.commit()
            raise HTTPException(429, "Too many wrong OTP tries. Request a new OTP.")
        if not secrets.compare_digest(_hash_otp(uid, phone, otp), saved_hash):
            db.execute("UPDATE call_otps SET attempts=attempts+1 WHERE user_id=?", (uid,))
            db.commit()
            raise HTTPException(400, "Incorrect OTP. Please try again.")
        db.execute("DELETE FROM call_otps WHERE user_id=?", (uid,))
        db.execute(
            "INSERT OR REPLACE INTO call_users(user_id, phone, verified, consent, enabled, lang, updated_at) "
            "VALUES(?,?,1,1,1,?,?)",
            (uid, phone, req.lang or "en-IN", datetime.now(IST).isoformat()),
        )
        db.commit()
    return {"ok": True, "verified": True, "enabled": True, "phone": phone}

@app.post("/calls/off")
def turn_calls_off(req: CallUserReq):
    uid = (req.user_id or "").strip()[:100]
    if not uid:
        raise HTTPException(400, "user_id is required")
    with db_lock:
        db.execute(
            "UPDATE call_users SET enabled=0, updated_at=? WHERE user_id=?",
            (datetime.now(IST).isoformat(), uid),
        )
        db.execute(
            "UPDATE scheduled_calls SET status='canceled' WHERE user_id=? AND status IN ('scheduled','retry_scheduled')",
            (uid,),
        )
        db.commit()
    return {"ok": True, "enabled": False}

@app.post("/calls/tasks/sync")
def sync_call_tasks(req: CallTasksSync):
    uid = (req.user_id or "").strip()[:100]
    if not uid:
        raise HTTPException(400, "user_id is required")
    now_epoch = time.time()
    kept_ids = set()
    scheduled_count = 0
    with db_lock:
        u = db.execute(
            "SELECT phone, verified, consent, enabled FROM call_users WHERE user_id=?",
            (uid,),
        ).fetchone()
        if not u or not u[1] or not u[2] or not u[3]:
            return {"ok": True, "enabled": False, "scheduled": 0}
        db.execute("UPDATE call_users SET lang=?, updated_at=? WHERE user_id=?", (req.lang or "en-IN", datetime.now(IST).isoformat(), uid))

        for t in req.tasks:
            tid = (t.id or "").strip()[:80]
            if not tid:
                continue
            kept_ids.add(tid)
            existing = db.execute(
                "SELECT call_date, call_time, status, attempts FROM scheduled_calls WHERE user_id=? AND task_id=?",
                (uid, tid),
            ).fetchone()
            if t.done:
                if existing:
                    db.execute("UPDATE scheduled_calls SET status='canceled' WHERE user_id=? AND task_id=?", (uid, tid))
                continue
            call_epoch, call_ist = _parse_ist_epoch(t.date, t.start)
            if call_epoch is None:
                continue
            if _is_quiet_hours_ist(call_ist):
                status = "quiet_skipped"
            elif call_epoch < now_epoch - 120:
                status = "past_skipped"
            else:
                status = "scheduled"
                scheduled_count += 1

            if existing:
                old_date, old_time, old_status, old_attempts = existing
                same_slot = (old_date == t.date and old_time == t.start)
                if same_slot and old_status in ("calling", "completed", "failed", "retry_scheduled", "canceled"):
                    # Preserve terminal/in-flight state (never re-call completed or exhausted tasks).
                    continue
                new_attempts = old_attempts if same_slot else 0
                db.execute(
                    "UPDATE scheduled_calls SET task=?, proof=?, call_date=?, call_time=?, call_at_epoch=?, "
                    "lang=?, status=?, attempts=?, next_try_epoch=? WHERE user_id=? AND task_id=?",
                    (t.task[:200], (t.proof or "")[:200], t.date, t.start, call_epoch,
                     req.lang or "en-IN", status, new_attempts, call_epoch, uid, tid),
                )
            else:
                db.execute(
                    "INSERT INTO scheduled_calls(user_id, task_id, task, proof, call_date, call_time, call_at_epoch, "
                    "lang, status, attempts, next_try_epoch) VALUES(?,?,?,?,?,?,?,?,?,0,?)",
                    (uid, tid, t.task[:200], (t.proof or "")[:200], t.date, t.start, call_epoch,
                     req.lang or "en-IN", status, call_epoch),
                )

        if req.synced_date:
            rows = db.execute(
                "SELECT task_id FROM scheduled_calls WHERE user_id=? AND call_date=? AND status IN ('scheduled','retry_scheduled')",
                (uid, req.synced_date),
            ).fetchall()
            for (tid,) in rows:
                if tid not in kept_ids:
                    db.execute("UPDATE scheduled_calls SET status='canceled' WHERE user_id=? AND task_id=?", (uid, tid))
        db.commit()
    return {"ok": True, "enabled": True, "scheduled": scheduled_count}

@app.post("/calls/tasks/cancel")
def cancel_call_task(req: CallTaskCancel):
    uid = (req.user_id or "").strip()[:100]
    tid = (req.task_id or "").strip()[:80]
    if not uid or not tid:
        raise HTTPException(400, "user_id and task_id are required")
    with db_lock:
        db.execute(
            "UPDATE scheduled_calls SET status='canceled' WHERE user_id=? AND task_id=? AND status IN ('scheduled','retry_scheduled','quiet_skipped')",
            (uid, tid),
        )
        db.commit()
    return {"ok": True}

@app.post("/calls/test")
def place_test_call(req: CallTestReq):
    uid = (req.user_id or "").strip()[:100]
    if not uid:
        raise HTTPException(400, "user_id is required")
    with db_lock:
        row = db.execute(
            "SELECT phone, verified, consent, enabled, lang FROM call_users WHERE user_id=?",
            (uid,),
        ).fetchone()
    if not row or not row[1] or not row[2] or not row[3]:
        raise HTTPException(403, "Verify your phone number and enable call reminders first.")
    phone, _, _, _, user_lang = row
    if phone not in _allowed_numbers():
        raise HTTPException(403, "This phone number is not in CALL_ALLOWED_NUMBERS.")
    if _is_quiet_hours_ist(datetime.now(IST)):
        raise HTTPException(403, "Quiet hours are active (9 PM – 8 AM IST). No calls placed.")
    ok, call_id, err = _trigger_sarvam_outbound(phone, req.task or "Quick check-in test", user_lang or "en-IN", "test", uid)
    if not ok:
        raise HTTPException(502, err)
    return {"ok": True, "call_id": call_id, "detail": "Test call triggered."}

@app.post("/calls/webhook")
async def call_webhook(request: Request):
    secret = os.environ.get("CALL_WEBHOOK_SECRET", "").strip()
    if secret:
        got = request.headers.get("x-webhook-secret", "") or request.query_params.get("secret", "")
        if not secrets.compare_digest(got, secret):
            raise HTTPException(401, "Invalid webhook secret")
    try:
        payload = await request.json()
    except ValueError:
        payload = {}
    meta = payload.get("metadata") or payload.get("webhook_config", {}).get("metadata") or {}
    uid = str(meta.get("user_id") or "").strip()
    tid = str(meta.get("task_id") or "").strip()
    raw_status = str(payload.get("status") or payload.get("call_status") or "").lower()
    if uid and tid and tid != "test":
        retryable = any(k in raw_status for k in ("no-answer", "no_answer", "busy", "failed", "unanswered", "missed"))
        with db_lock:
            row = db.execute(
                "SELECT attempts, status FROM scheduled_calls WHERE user_id=? AND task_id=?",
                (uid, tid),
            ).fetchone()
            if row and row[1] != "canceled":
                attempts = row[0]
                if retryable and attempts < 2:
                    retry_epoch = time.time() + RETRY_DELAY_SEC
                    if _is_quiet_hours_ist(datetime.fromtimestamp(retry_epoch, tz=IST)):
                        db.execute("UPDATE scheduled_calls SET status='quiet_skipped', last_error=? WHERE user_id=? AND task_id=?", (raw_status[:120], uid, tid))
                    else:
                        db.execute("UPDATE scheduled_calls SET status='retry_scheduled', next_try_epoch=?, last_error=? WHERE user_id=? AND task_id=?", (retry_epoch, raw_status[:120], uid, tid))
                elif retryable:
                    db.execute("UPDATE scheduled_calls SET status='failed', last_error=? WHERE user_id=? AND task_id=?", (raw_status[:120], uid, tid))
                else:
                    db.execute("UPDATE scheduled_calls SET status='completed' WHERE user_id=? AND task_id=?", (uid, tid))
                db.commit()
    return {"ok": True}

app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..", "frontend"), html=True))
