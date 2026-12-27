import base64, io, json, os, sqlite3, time, uuid
from fastapi import FastAPI, Form, HTTPException, UploadFile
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
    # every API call is a POST or /patterns; the page files stay public
    if CODE and (request.method == "POST" or request.url.path == "/patterns"):
        if request.headers.get("x-code", "") != CODE:
            return JSONResponse({"detail": "Wrong access code"}, status_code=401)
    return await call_next(request)
db = sqlite3.connect("saathi.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS reasons(task TEXT, reason TEXT)")
VOICE = "en hi bn ta te kn ml mr gu pa od ur".split()
SPEAKERS = {
    "en-IN": ("priya", "shubh_en_narration", "shubh"),
    "hi-IN": ("priya_hi_recovery", "aayan_hi_conversational", "priya", "shubh_hi_customer"),
    "bn-IN": ("roopa_bn_conversational", "bimal_bn_suspense", "priya"),
    "ta-IN": ("gokul_ta_narration", "vijay_ta_narration", "priya"),
    "te-IN": ("kavitha_te_conversation", "kavitha_te_narration", "priya"),
    "kn-IN": ("chaitra_kn_conversation", "chaitra_kn_narration", "priya"),
    "ml-IN": ("ishita", "priya", "shubh"),
    "mr-IN": ("ishita_mr_conversational", "mrunal_mr_narration", "priya"),
    "gu-IN": ("pooja_gu_conversational", "bhavik_gu_conversation", "priya"),
    "pa-IN": ("anand_pa_conversation", "harpreet_pa_narration", "priya"),
    "od-IN": ("priya", "shubh"),
}
REASONS = {"busy": "Busy with other work", "confused": "Confused or stuck", "big": "Task feels too big",
           "mood": "Not in the mood", "sick": "Sick or emergency"}

def llm(system, user):
    if client is None:
        raise HTTPException(503, "Sarvam API key is not configured")
    r = client.chat.completions(model="sarvam-105b", reasoning_effort=None, messages=[
        {"role": "system", "content": "You are Bahana, a kind study and task companion. Never scold or shame. "
         "Reply in simple English, no markdown. " + system}, {"role": "user", "content": user}])
    return r.choices[0].message.content.strip()

def pick(state, question, options):
    a = client.decisions.create(model="sarvam-prism", state=state, questions={
        "q": {"type": "choice", "instructions": question, "criteria": options}}).answers["q"]
    return a.choice

class Text(BaseModel):
    text: str
    task: str = ""
    extra: str = ""
    speaker: str = ""

@app.post("/plan")
def plan(x: Text):
    language = x.extra or "en-IN"
    out = llm('Respond in the selected language: ' + language + '. Return only a JSON list: [{"task":str,"time":"HH:MM" or "","minutes":int,'
              '"proof":str,"type":"study"|"bill"|"call"|"other"}]. 24-hour time. Never invent a time. '
              '"proof" is what the user says they will show or do to prove the task is done. Use "" if not said. '
              'If the task is a break (the user says break in any language), set "proof" to "" and "type" to "break". '
              'A break never needs proof. If the text only asks about pending tasks or says to keep tasks pending, and gives no new task, return [].', x.text)
    items = json.loads(out[out.find("["):out.rfind("]") + 1])
    for it in items:
        if it.get("type") == "break" or "break" in str(it.get("task", "")).lower():
            it["proof"] = ""
            it["type"] = "break"
    return items

@app.post("/cannot")
def cannot(x: Text):
    key = pick(f"Task: {x.task}\nReason: {x.text}", "Why can they not do it now?", REASONS)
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

@app.get("/patterns")
def patterns():
    rows = db.execute("SELECT reason, COUNT(*) FROM reasons GROUP BY reason ORDER BY 2 DESC").fetchall()
    return {"reply": "Most common blocker: " + REASONS[rows[0][0]] if rows else "No blockers yet."}

@app.post("/say")
def say(x: Text):
    if client is None:
        return {"text": x.text, "audio": None, "error": "sarvam_key_missing"}
    lang, text = x.extra, x.text
    if lang != "en-IN":
        try:
            text = client.text.translate(input=text[:2000], source_language_code="en-IN",
                                         target_language_code=lang, model="sarvam-translate:v1").translated_text
        except Exception:
            pass
    audio = None
    if lang in SPEAKERS:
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
    raw = file.file.read()
    if (file.filename or "").lower().endswith(".txt"):
        return {"text": raw.decode("utf-8", "ignore")[:6000]}
    # Sarvam Document Parse (Sarvam Vision): OCR the PDF or photo and keep the text blocks.
    job = client.doc_ai.parse(file=[(file.filename, raw, file.content_type)],
                              idempotency_key=str(uuid.uuid4()),
                              language=lang, output_format="md")
    status = "running"
    for _ in range(60):
        status = str(client.doc_ai.get_status(job.job_id).status).lower()
        if status not in ("pending", "running", "accepted"):
            break
        time.sleep(2)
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

class Chat(BaseModel):
    name: str
    habit: str
    history: list  # [{"role": "user", "content": "..."}]

@app.post("/checkin")
def checkin(c: Chat):
    path = os.path.join(os.path.dirname(__file__), "coach.txt")
    with open(path, encoding="utf-8") as f:
        prompt = f.read().replace("{name}", c.name).replace("{habit}", c.habit)
    start = [{"role": "user", "content": "(The call has connected.)"}]
    r = client.chat.completions(model="sarvam-105b", reasoning_effort=None,
        messages=[{"role": "system", "content": prompt}] + start + c.history)
    return {"reply": r.choices[0].message.content}

app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..", "frontend"), html=True))
