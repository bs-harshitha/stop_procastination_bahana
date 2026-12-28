// Bahaana "Kal Se Rescue": integrated "I'm stuck" flow with Blob Chase & Teach the Pet.
// Never ticks tasks, never removes rewards, and never scolds.
(() => {
  const STARS_KEY = "bahanaRescueStars";
  const LEGACY_STARS_KEY = "stars";
  const REASONS = [
    { key: "Too big", emoji: "🧱", tip: "Do only the first 2 minutes." },
    { key: "Confused", emoji: "🤔", tip: "Say what you don't understand in one line." },
    { key: "Bored", emoji: "🥱", tip: "Let's race the clock!" },
    { key: "Distracted", emoji: "📱", tip: "Put your phone face down, away from your hand." },
    { key: "Tired", emoji: "💧", tip: "Stretch, drink water, then do one small part." }
  ];

  // Fallback translations across all 12 Bahaana languages so tips & prompts
  // display in the selected language even offline or before /say responds.
  const LOCAL_TIPS = {
    "en-IN": {
      "Too big": "Do only the first 2 minutes.",
      "Confused": "Say what you don't understand in one line.",
      "Bored": "Let's race the clock!",
      "Distracted": "Put your phone face down, away from your hand.",
      "Tired": "Stretch, drink water, then do one small part.",
      teachIntro: "Teach me one thing you learned from this task.",
      timeUp: "Time! Tap the button if you did a step, or go again. Good try.",
      win: "Well done! Now finish the task and show me your proof.",
      tryAgain: "Nearly there! Look once more and try again."
    },
    "hi-IN": {
      "Too big": "सिर्फ़ पहले 2 मिनट करो।",
      "Confused": "जो समझ नहीं आ रहा उसे एक लाइन में लिखो।",
      "Bored": "चलो घड़ी से रेस लगाते हैं!",
      "Distracted": "फ़ोन उल्टा करके अपने हाथ से दूर रखो।",
      "Tired": "थोड़ा स्ट्रेच करो, पानी पियो, फिर एक छोटा हिस्सा करो।",
      teachIntro: "इस काम से सीखी हुई कोई एक बात मुझे सिखाओ।",
      timeUp: "समय पूरा! अगर एक कदम किया है तो बटन दबाओ, या फिर से खेलो। अच्छी कोशिश।",
      win: "शाबाश! अब काम पूरा करो और मुझे अपना सबूत दिखाओ।",
      tryAgain: "लगभग पहुँच गए! एक बार फिर देखकर दोबारा कोशिश करो।"
    },
    "bn-IN": {
      "Too big": "শুধু প্রথম ২ মিনিট করো।",
      "Confused": "যা বুঝতে পারছো না তা এক লাইনে বলো।",
      "Bored": "চলো ঘড়ির সাথে রেস করি!",
      "Distracted": "ফোনটা উল্টো করে হাত থেকে দূরে রাখো।",
      "Tired": "একটু স্ট্রেচ করো, জল খাও, তারপর একটা ছোট অংশ করো।",
      teachIntro: "এই কাজ থেকে শেখা একটা জিনিস আমাকে শেখাও।",
      timeUp: "সময় শেষ! একটা ধাপ করলে বোতামে ট্যাপ করো, বা আবার খেলো। ভালো চেষ্টা।",
      win: "দারুণ! এবার কাজটা শেষ করে আমাকে তোমার প্রমাণ দেখাও।",
      tryAgain: "প্রায় হয়ে গেছে! আরেকবার দেখে আবার চেষ্টা করো।"
    },
    "ta-IN": {
      "Too big": "முதல் 2 நிமிடங்கள் மட்டும் செய்யுங்கள்.",
      "Confused": "புரியாததை ஒரு வரியில் சொல்லுங்கள்.",
      "Bored": "கடிகாரத்துடன் போட்டி போடலாம்!",
      "Distracted": "போனை கவிழ்த்து கைக்கெட்டாத தூரத்தில் வையுங்கள்.",
      "Tired": "சற்று நீட்டி, தண்ணீர் குடித்து, ஒரு சிறிய பகுதியைச் செய்யுங்கள்.",
      teachIntro: "இந்தப் பணியில் கற்றுக்கொண்ட ஒரு விஷயத்தை எனக்குச் சொல்லிக்கொடுங்கள்.",
      timeUp: "நேரம் முடிந்தது! ஒரு படி முடித்திருந்தால் பட்டனை அழுத்துங்கள், அல்லது மீண்டும் விளையாடுங்கள். நல்ல முயற்சி.",
      win: "அருமை! இப்போது பணியை முடித்து உங்கள் ஆதாரத்தைக் காட்டுங்கள்.",
      tryAgain: "கிட்டத்தட்ட வந்துவிட்டீர்கள்! மீண்டும் ஒருமுறை பார்த்து முயற்சி செய்யுங்கள்."
    },
    "te-IN": {
      "Too big": "మొదటి 2 నిమిషాలు మాత్రమే చేయండి.",
      "Confused": "మీకు అర్థం కానిది ఒక లైన్‌లో చెప్పండి.",
      "Bored": "గడియారంతో పోటీ పడదాం!",
      "Distracted": "ఫోన్‌ను బోర్లా పెట్టి చేతికి దూరంగా ఉంచండి.",
      "Tired": "కొంచెం స్ట్రెచ్ చేసి, నీళ్లు తాగి, ఒక చిన్న భాగం చేయండి.",
      teachIntro: "ఈ పని నుండి మీరు నేర్చుకున్న ఒక విషయాన్ని నాకు నేర్పండి.",
      timeUp: "సమయం పూర్తయింది! ఒక అడుగు వేసి ఉంటే బటన్ నొక్కండి, లేదా మళ్లీ ఆడండి. మంచి ప్రయత్నం.",
      win: "శభాష్! ఇప్పుడు పనిని పూర్తి చేసి మీ రుజువు చూపించండి.",
      tryAgain: "దాదాపు వచ్చేసింది! మళ్లీ ఒకసారి చూసి ప్రయత్నించండి."
    },
    "kn-IN": {
      "Too big": "ಮೊದಲ 2 ನಿಮಿಷಗಳು ಮಾತ್ರ ಮಾಡಿ.",
      "Confused": "ನಿಮಗೆ ಅರ್ಥವಾಗದ್ದನ್ನು ಒಂದು ಸಾಲಿನಲ್ಲಿ ಹೇಳಿ.",
      "Bored": "ಗಡಿಯಾರದ ಜೊತೆ ರೇಸ್ ಆಡೋಣ!",
      "Distracted": "ಫೋನನ್ನು ಉಲ್ಟಾ ಮಾಡಿ ಕೈಗೆ ಸಿಗದಂತೆ ದೂರ ಇಡಿ.",
      "Tired": "ಸ್ವಲ್ಪ ಸ್ಟ್ರೆಚ್ ಮಾಡಿ, ನೀರು ಕುಡಿದು, ಒಂದು ಸಣ್ಣ ಭಾಗ ಮಾಡಿ.",
      teachIntro: "ಈ ಕೆಲಸದಿಂದ ನೀವು ಕಲಿತ ಒಂದು ವಿಷಯವನ್ನು ನನಗೆ ಕಲಿಸಿ.",
      timeUp: "ಸಮಯ ಮುಗಿಯಿತು! ಒಂದು ಹೆಜ್ಜೆ ಮಾಡಿದ್ದರೆ ಬಟನ್ ಒತ್ತಿ, ಅಥವಾ ಮತ್ತೆ ಆಡಿ. ಒಳ್ಳೆಯ ಪ್ರಯತ್ನ.",
      win: "ಶಹಬ್ಬಾಸ್! ಈಗ ಕೆಲಸ ಮುಗಿಸಿ ನಿಮ್ಮ ಪುರಾವೆ ತೋರಿಸಿ.",
      tryAgain: "ಬಹುತೇಕ ಬಂದಿದೆ! ಇನ್ನೊಮ್ಮೆ ನೋಡಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ."
    },
    "ml-IN": {
      "Too big": "ആദ്യത്തെ 2 മിനിറ്റ് മാത്രം ചെയ്യൂ.",
      "Confused": "മനസ്സിലാകാത്തത് ഒരു വരിയിൽ പറയൂ.",
      "Bored": "ക്ലോക്കിനോട് മത്സരിക്കാം!",
      "Distracted": "ഫോൺ കമഴ്ത്തി കൈയിൽ നിന്ന് അകലെ വയ്ക്കൂ.",
      "Tired": "കുറച്ച് സ്ട്രെച്ച് ചെയ്യൂ, വെള്ളം കുടിക്കൂ, എന്നിട്ട് ഒരു ചെറിയ ഭാഗം ചെയ്യൂ.",
      teachIntro: "ഈ ജോലിയിൽ നിന്ന് നിങ്ങൾ പഠിച്ച ഒരു കാര്യം എന്നെ പഠിപ്പിക്കൂ.",
      timeUp: "സമയം കഴിഞ്ഞു! ഒരു ചുവട് ചെയ്തെങ്കിൽ ബട്ടൺ അമർത്തൂ, അല്ലെങ്കിൽ വീണ്ടും കളിക്കൂ. നല്ല ശ്രമം.",
      win: "കൊള്ളാം! ഇനി ജോലി പൂർത്തിയാക്കി നിങ്ങളുടെ തെളിവ് കാണിക്കൂ.",
      tryAgain: "ഏകദേശം എത്തി! ഒരിക്കൽ കൂടി നോക്കി വീണ്ടും ശ്രമിക്കൂ."
    },
    "mr-IN": {
      "Too big": "फक्त पहिली 2 मिनिटे करा.",
      "Confused": "जे समजत नाही ते एका ओळीत लिहा.",
      "Bored": "चला घड्याळासोबत शर्यत लावूया!",
      "Distracted": "फोन उलटा करून हातापासून दूर ठेवा.",
      "Tired": "थोडे स्ट्रेच करा, पाणी प्या, मग एक छोटा भाग करा.",
      teachIntro: "या कामातून शिकलेली एक गोष्ट मला शिकवा.",
      timeUp: "वेळ संपली! एक पाऊल केले असेल तर बटण दाबा, किंवा पुन्हा खेळा. छान प्रयत्न.",
      win: "शाबास! आता काम पूर्ण करा आणि मला तुमचा पुरावा दाखवा.",
      tryAgain: "जवळपास पोहोचलात! पुन्हा एकदा पाहून प्रयत्न करा."
    },
    "gu-IN": {
      "Too big": "ફક્ત પહેલી 2 મિનિટ કરો.",
      "Confused": "જે સમજાતું નથી તે એક લીટીમાં કહો.",
      "Bored": "ચાલો ઘડિયાળ સાથે રેસ લગાવીએ!",
      "Distracted": "ફોન ઊંધો કરીને હાથથી દૂર રાખો.",
      "Tired": "થોડું સ્ટ્રેચ કરો, પાણી પીઓ, પછી એક નાનો ભાગ કરો.",
      teachIntro: "આ કામમાંથી શીખેલી એક વાત મને શીખવો.",
      timeUp: "સમય પૂરો! એક પગલું કર્યું હોય તો બટન દબાવો, અથવા ફરી રમો. સરસ પ્રયત્ન.",
      win: "શાબાશ! હવે કામ પૂરું કરો અને મને તમારો પુરાવો બતાવો.",
      tryAgain: "લગભગ પહોંચી ગયા! ફરી એકવાર જોઈને પ્રયત્ન કરો."
    },
    "pa-IN": {
      "Too big": "ਸਿਰਫ਼ ਪਹਿਲੇ 2 ਮਿੰਟ ਕਰੋ।",
      "Confused": "ਜੋ ਸਮਝ ਨਹੀਂ ਆ ਰਿਹਾ ਉਹ ਇੱਕ ਲਾਈਨ ਵਿੱਚ ਦੱਸੋ।",
      "Bored": "ਚਲੋ ਘੜੀ ਨਾਲ ਦੌੜ ਲਾਈਏ!",
      "Distracted": "ਫ਼ੋਨ ਉਲਟਾ ਕਰਕੇ ਹੱਥ ਤੋਂ ਦੂਰ ਰੱਖੋ।",
      "Tired": "ਥੋੜ੍ਹਾ ਸਟ੍ਰੈਚ ਕਰੋ, ਪਾਣੀ ਪੀਓ, ਫਿਰ ਇੱਕ ਛੋਟਾ ਹਿੱਸਾ ਕਰੋ।",
      teachIntro: "ਇਸ ਕੰਮ ਤੋਂ ਸਿੱਖੀ ਹੋਈ ਇੱਕ ਗੱਲ ਮੈਨੂੰ ਸਿਖਾਓ।",
      timeUp: "ਸਮਾਂ ਪੂਰਾ! ਜੇ ਇੱਕ ਕਦਮ ਕੀਤਾ ਹੈ ਤਾਂ ਬਟਨ ਦਬਾਓ, ਜਾਂ ਦੁਬਾਰਾ ਖੇਡੋ। ਚੰਗੀ ਕੋਸ਼ਿਸ਼।",
      win: "ਸ਼ਾਬਾਸ਼! ਹੁਣ ਕੰਮ ਪੂਰਾ ਕਰੋ ਅਤੇ ਮੈਨੂੰ ਆਪਣਾ ਸਬੂਤ ਦਿਖਾਓ।",
      tryAgain: "ਲਗਭਗ ਪਹੁੰਚ ਗਏ! ਇੱਕ ਵਾਰ ਫਿਰ ਵੇਖ ਕੇ ਕੋਸ਼ਿਸ਼ ਕਰੋ।"
    },
    "od-IN": {
      "Too big": "କେବଳ ପ୍ରଥମ ୨ ମିନିଟ୍ କରନ୍ତୁ।",
      "Confused": "ଯାହା ବୁଝି ହେଉନାହିଁ ତାହା ଗୋଟିଏ ଧାଡ଼ିରେ କୁହନ୍ତୁ।",
      "Bored": "ଚାଲ ଘଡ଼ି ସହିତ ଦୌଡ଼ିବା!",
      "Distracted": "ଫୋନ୍ ଓଲଟାଇ ହାତଠାରୁ ଦୂରରେ ରଖନ୍ତୁ।",
      "Tired": "ଟିକେ ଷ୍ଟ୍ରେଚ୍ କରନ୍ତୁ, ପାଣି ପିଅନ୍ତୁ, ତାପରେ ଗୋଟିଏ ଛୋଟ ଅଂଶ କରନ୍ତୁ।",
      teachIntro: "ଏହି କାମରୁ ଶିଖିଥିବା ଗୋଟିଏ କଥା ମୋତେ ଶିଖାନ୍ତୁ।",
      timeUp: "ସମୟ ସରିଲା! ଗୋଟିଏ ପଦକ୍ଷେପ କରିଥିଲେ ବଟନ୍ ଦବାନ୍ତୁ, କିମ୍ବା ପୁଣି ଖେଳନ୍ତୁ। ଭଲ ଚେଷ୍ଟਾ।",
      win: "ଶାବାସ! ଏବେ କାମ ଶେଷ କରି ମୋତେ ଆପଣଙ୍କ ପ୍ରମାଣ ଦେଖାନ୍ତୁ।",
      tryAgain: "ପ୍ରାୟ ପହଞ୍ଚିଗଲେ! ଆଉଥରେ ଦେଖି ଚେଷ୍ଟା କରନ୍ତୁ।"
    },
    "ur-IN": {
      "Too big": "صرف پہلے 2 منٹ کریں۔",
      "Confused": "جو سمجھ نہیں آ رہا وہ ایک سطر میں لکھیں۔",
      "Bored": "چلو گھڑی سے دوڑ لگاتے ہیں!",
      "Distracted": "فون الٹا کر کے ہاتھ سے دور رکھ دیں۔",
      "Tired": "تھوڑا اسٹریچ کریں، پانی پیئیں، پھر ایک چھوٹا حصہ کریں۔",
      teachIntro: "اس کام سے سیکھی ہوئی ایک بات مجھے سکھائیں۔",
      timeUp: "وقت ختم! اگر ایک قدم کیا ہے تو بٹن دبائیں، یا دوبارہ کھیلیں۔ اچھی کوشش۔",
      win: "شاباش! اب کام مکمل کریں اور مجھے اپنا ثبوت دکھائیں۔",
      tryAgain: "تقریباً پہنچ گئے! ایک بار پھر دیکھ کر دوبارہ کوشش کریں۔"
    }
  };

  let timer = null;
  let currentTask = "";
  let currentReason = "";
  let speakSeq = 0;

  const overlay = () => document.getElementById("rescueOverlay");
  const B = () => window.Bahana || null;

  function getStars() {
    const a = Number(localStorage.getItem(STARS_KEY) || 0) || 0;
    const b = Number(localStorage.getItem(LEGACY_STARS_KEY) || 0) || 0;
    return Math.max(0, Math.floor(Math.max(a, b)));
  }

  function hasCap() {
    return getStars() >= 3;
  }

  function addStar() {
    const next = getStars() + 1;
    localStorage.setItem(STARS_KEY, String(next));
    updateBadge();
    try { B()?.refreshPet?.(); } catch (e) {}
    try { B()?.refreshRewardsCard?.(); } catch (e) {}
    return next;
  }

  function getLang() {
    try {
      const l = B()?.lang?.();
      if (l) return l;
    } catch (e) {}
    try {
      const p = JSON.parse(localStorage.getItem("saathiProfile") || "null");
      if (p?.lang) return p.lang;
    } catch (e) {}
    return "en-IN";
  }

  function getSpeaker() {
    try { return B()?.petSpeaker?.() || "priya"; } catch (e) { return "priya"; }
  }

  function localText(fallbackKey, englishText) {
    if (!fallbackKey) return englishText;
    const dict = LOCAL_TIPS[getLang()] || LOCAL_TIPS["en-IN"];
    return dict?.[fallbackKey] || englishText;
  }

  function updateBadge() {
    const stars = getStars();
    const badge = document.getElementById("stuckBadge");
    if (badge) {
      badge.textContent = "⭐ " + stars + (stars >= 3 ? " · 🧢" : "");
    }
  }

  function el(tag, text, cls, onClick) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    if (onClick) node.onclick = onClick;
    return node;
  }

  function getPendingTasks() {
    try {
      const list = B()?.getPendingTasks?.();
      if (Array.isArray(list)) return list;
    } catch (e) {}
    try {
      const raw = JSON.parse(localStorage.getItem("saathiDays") || "{}");
      if (!raw || typeof raw !== "object") return [];
      const out = [];
      const seen = new Set();
      Object.entries(raw).forEach(([date, arr]) => {
        if (!Array.isArray(arr)) return;
        arr.forEach(t => {
          if (t && !t.done && t.task) {
            const key = String(t.task).trim().toLowerCase();
            if (!seen.has(key)) {
              seen.add(key);
              out.push({ task: String(t.task), start: t.start || "", end: t.end || "", date });
            }
          }
        });
      });
      return out;
    } catch (e) {
      return [];
    }
  }

  function petSvgEl() {
    return overlay()?.querySelector(".rescuePet .psvg") || null;
  }

  function setRescuePetState(state) {
    const svg = petSvgEl();
    if (!svg) return;
    svg.classList.remove("idle", "happy", "jump", "wave", "talk", "sleep");
    if (state) svg.classList.add(state);
    if (state === "jump") svg.classList.add("happy");
  }

  function stopRescueAudio() {
    speakSeq++;
    try { B()?.stopAudio?.(); } catch (e) {}
    try { if ("speechSynthesis" in window) speechSynthesis.cancel(); } catch (e) {}
    const svg = petSvgEl();
    if (svg) svg.classList.remove("talk");
  }

  async function postJson(url, text, extra = "", task = "") {
    const body = JSON.stringify({
      text,
      task: task || currentTask || "",
      extra: extra || getLang(),
      speaker: getSpeaker()
    });
    if (B()?.api) {
      return B().api(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body
      });
    }
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-code": localStorage.code || "" },
      body
    });
    if (!r.ok) throw Error(String(r.status));
    return r.json();
  }

  async function speakRescue(node, englishText, fallbackKey = "") {
    const mySeq = ++speakSeq;
    const lang = getLang();
    const initial = localText(fallbackKey, englishText);
    if (node) node.textContent = initial;
    try { B()?.stopAudio?.(); } catch (e) {}
    try { if ("speechSynthesis" in window) speechSynthesis.cancel(); } catch (e) {}

    const onStart = () => {
      if (mySeq !== speakSeq) return;
      const svg = petSvgEl();
      if (svg) svg.classList.add("talk");
    };
    const onEnd = () => {
      const svg = petSvgEl();
      if (svg) svg.classList.remove("talk");
    };

    try {
      const r = await postJson("/say", englishText, lang, currentTask);
      if (mySeq !== speakSeq) return;
      if (r?.text && node) node.textContent = r.text;
      if (r?.audio && B()?.playAudio) {
        const played = await B().playAudio(r.audio, onStart, onEnd);
        if (played) return;
      } else if (r?.audio) {
        const a = new Audio("data:audio/wav;base64," + r.audio);
        a.onended = onEnd;
        a.onerror = onEnd;
        onStart();
        await a.play();
        return;
      }
    } catch (e) {
      // Fall back to local text + browser speech below.
    }

    if (mySeq !== speakSeq) return;
    const speakText = node?.textContent || initial;
    try {
      const ok = B()?.browserSpeak?.(speakText, lang);
      if (!ok) onEnd();
    } catch (e) {
      onEnd();
    }
  }

  function close() {
    clearInterval(timer);
    timer = null;
    stopRescueAudio();
    const ov = overlay();
    if (ov) ov.classList.add("hidden");
    updateBadge();
  }

  function renderScreen(titleText, bodyNodes, bubbleText = "", petState = "idle") {
    clearInterval(timer);
    timer = null;
    stopRescueAudio();

    const ov = overlay();
    if (!ov) return;

    const sheet = el("div", null, "sheet rescueSheet");

    const topRow = el("div", null, "rescueTop");
    const heading = el("h2", titleText);
    const stars = getStars();
    const pill = el("span", "⭐ " + stars + (stars >= 3 ? " · 🧢" : ""), "stuckBadge");
    topRow.append(heading, pill);

    const head = el("div", null, "rescueHead");
    const petWrap = el("div", null, "rescuePet");
    try {
      petWrap.innerHTML = B()?.petSVG?.() || "🐶";
    } catch (e) {
      petWrap.textContent = "🐶";
    }
    const bubble = el("p", bubbleText || "No rush. One tiny step at a time.", "rescueBubble");
    head.append(petWrap, bubble);

    const content = el("div", null, "rescueBody");
    bodyNodes.filter(Boolean).forEach(n => content.append(n));

    const closeBtn = el("button", "Close", "rescueBtn rescueCloseBtn", close);
    closeBtn.type = "button";

    sheet.append(topRow, head, content, closeBtn);
    ov.replaceChildren(sheet);
    ov.classList.remove("hidden");
    ov.scrollTop = 0;

    setRescuePetState(petState);
    return { bubble, pill };
  }

  function kalSeBlobSVG() {
    return `<svg class="kalSeSvg" viewBox="0 0 180 150" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Sleepy Kal Se blob">
      <defs>
        <radialGradient id="ksGrad" cx="40%" cy="30%" r="72%">
          <stop offset="0%" stop-color="#c9b4d9"/>
          <stop offset="60%" stop-color="#8d78a6"/>
          <stop offset="100%" stop-color="#5d4d73"/>
        </radialGradient>
      </defs>
      <ellipse cx="90" cy="136" rx="58" ry="9" fill="#172a3a" opacity="0.2"/>
      <path d="M28 96 C22 52 52 24 90 24 C128 24 158 52 152 96 C148 124 128 134 90 134 C52 134 32 124 28 96 Z" fill="url(#ksGrad)" stroke="#172a3a" stroke-width="4" stroke-linejoin="round"/>
      <ellipse cx="58" cy="92" rx="10" ry="6" fill="#bd7f89" opacity="0.65"/>
      <ellipse cx="122" cy="92" rx="10" ry="6" fill="#bd7f89" opacity="0.65"/>
      <path d="M58 80 Q68 88 78 80" fill="none" stroke="#172a3a" stroke-width="4" stroke-linecap="round"/>
      <path d="M102 80 Q112 88 122 80" fill="none" stroke="#172a3a" stroke-width="4" stroke-linecap="round"/>
      <ellipse cx="90" cy="97" rx="7" ry="5" fill="#172a3a"/>
      <text x="128" y="34" font-family="Georgia,serif" font-weight="700" font-size="18" fill="#172a3a">z</text>
      <text x="142" y="20" font-family="Georgia,serif" font-weight="700" font-size="22" fill="#931221">Z</text>
      <text x="90" y="60" text-anchor="middle" font-family="Georgia,serif" font-style="italic" font-weight="700" font-size="16" fill="#fff4d8">Kal Se</text>
    </svg>`;
  }

  function open() {
    updateBadge();
    const pending = getPendingTasks().slice(0, 6);
    const nodes = [];

    if (pending.length) {
      pending.forEach(t => {
        const label = t.task + (t.start ? ` (${t.start})` : "");
        const btn = el("button", label, "rescueBtn rescueTaskBtn", () => pickReason(t.task));
        btn.type = "button";
        nodes.push(btn);
      });
    } else {
      nodes.push(el("p", "No pending tasks found yet. Type one below to get unstuck.", "rescueNote"));
    }

    const input = document.createElement("input");
    input.type = "text";
    input.className = "rescueInput";
    input.placeholder = "Or type a task";
    input.setAttribute("aria-label", "Or type a task");

    const nextBtn = el("button", "Next", "rescueBtn primary", () => {
      const val = input.value.trim();
      if (val) pickReason(val);
      else input.focus();
    });
    nextBtn.type = "button";
    input.addEventListener("keydown", e => {
      if (e.key === "Enter") nextBtn.click();
    });

    nodes.push(input, nextBtn);
    nodes.push(el("p", "Games earn stars & a pet cap, and never tick a task without normal proof.", "rescueFoot"));

    renderScreen("Kal Se Rescue", nodes, "Which task are you stuck on?", "wave");
  }

  function pickReason(taskName) {
    currentTask = taskName;
    const nodes = [];
    nodes.push(el("div", "Task: " + taskName, "rescueTaskTag"));

    REASONS.forEach((r, idx) => {
      const btn = el("button", `${r.emoji} ${r.key}`, `rescueBtn rescueReasonBtn r${idx}`, () => showTip(r));
      btn.type = "button";
      btn.dataset.reason = r.key;
      nodes.push(btn);
    });

    const back = el("button", "← Pick another task", "rescueBtn rescueGhostBtn", open);
    back.type = "button";
    nodes.push(back);

    renderScreen("What's stopping you?", nodes, "Tell me honestly — I'll never scold you.", "idle");
  }

  function showTip(reason) {
    currentReason = reason.key;
    const tipText = localText(reason.key, reason.tip);
    const nodes = [
      el("div", `${reason.emoji} ${reason.key} · ${currentTask}`, "rescueTaskTag")
    ];

    const chaseBtn = el("button", "🫧 Play Blob Chase (5 min)", "rescueBtn rescueChaseBtn", startBlobChase);
    chaseBtn.type = "button";
    const teachBtn = el("button", "🎓 Teach the Pet", "rescueBtn rescueTeachBtn", startTeach);
    teachBtn.type = "button";
    const backBtn = el("button", "← Pick another reason", "rescueBtn rescueGhostBtn", () => pickReason(currentTask));
    backBtn.type = "button";

    nodes.push(chaseBtn, teachBtn, backBtn);

    const { bubble } = renderScreen("Your tiny tip", nodes, tipText, "wave");
    postJson("/reason", reason.key, "", currentTask).catch(() => {});
    speakRescue(bubble, reason.tip, reason.key);
  }

  function startBlobChase() {
    const stage = el("div", null, "rescueStage");
    const blob = el("div", null, "kalSeBlob");
    blob.innerHTML = kalSeBlobSVG();
    blob.style.transform = "scale(1)";
    stage.append(blob);

    const clock = el("div", "5:00", "rescueClock");
    clock.id = "rescueClock";

    const note = el("p", "Work on your task. Kal Se shrinks as you go.", "rescueNote");
    const stepBtn = el("button", "I did a step! (+1 ⭐)", "rescueBtn primary", () => win("blob"));
    stepBtn.type = "button";
    const againBtn = el("button", "Restart 5:00", "rescueBtn rescueGhostBtn", startBlobChase);
    againBtn.type = "button";

    const nodes = [
      el("div", "Task: " + currentTask, "rescueTaskTag"),
      stage,
      clock,
      note,
      stepBtn,
      againBtn
    ];

    const { bubble } = renderScreen("Chase away Kal Se", nodes, "5 minutes — let's shrink Kal Se together!", "idle");

    const end = Date.now() + 300000;
    timer = setInterval(() => {
      const s = Math.max(0, Math.round((end - Date.now()) / 1000));
      clock.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
      const scale = 0.2 + 0.8 * (s / 300);
      blob.style.transform = `scale(${scale.toFixed(3)})`;
      if (s <= 0) {
        clearInterval(timer);
        timer = null;
        speakRescue(bubble, "Time! Tap the button if you did a step, or go again. Good try.", "timeUp");
      }
    }, 1000);
  }

  function startTeach() {
    const promptLine = el("div", "Task: " + currentTask, "rescueTaskTag");
    const textarea = document.createElement("textarea");
    textarea.className = "rescueTextarea";
    textarea.rows = 4;
    textarea.placeholder = "Explain one thing you learned...";
    textarea.setAttribute("aria-label", "Explain one thing you learned");

    const status = el("p", "", "rescueNote");
    let question = "";
    let firstExplanation = "";

    const sendBtn = el("button", "Tell the pet", "rescueBtn primary", async () => {
      const text = textarea.value.trim();
      if (!text) {
        textarea.focus();
        return;
      }
      sendBtn.disabled = true;
      status.textContent = question ? "Checking your answer…" : "Thinking of a question…";

      try {
        if (!question) {
          const r = await postJson("/question", text, "", currentTask);
          question = (r?.reply || "").trim() || "Can you give one simple example of that?";
          firstExplanation = text;
          textarea.value = "";
          textarea.placeholder = "Write your answer to the pet's question...";
          sendBtn.textContent = "Check my answer";
          status.textContent = "Answer the pet's question above.";
          speakRescue(bubble, question);
        } else {
          const extra = "Question: " + question + "\nStudent explained: " + firstExplanation;
          const r = await postJson("/check", text, extra, currentTask);
          if (r?.mark === "clear") {
            return win("teach");
          }
          const retryMsg = (r?.reply && r.reply.trim())
            ? r.reply.trim()
            : "Nearly there! Look once more and try again. " + question;
          status.textContent = "Take your time and try again.";
          speakRescue(bubble, retryMsg, r?.reply ? "" : "tryAgain");
        }
      } catch (e) {
        status.textContent = "I couldn't reach the server. Please try again.";
      } finally {
        sendBtn.disabled = false;
      }
    });
    sendBtn.type = "button";

    const backBtn = el("button", "← Play Blob Chase instead", "rescueBtn rescueGhostBtn", startBlobChase);
    backBtn.type = "button";

    const nodes = [promptLine, textarea, sendBtn, status, backBtn];
    const { bubble } = renderScreen("Teach the Pet", nodes, localText("teachIntro", "Teach me one thing you learned from this task."), "wave");
    speakRescue(bubble, "Teach me one thing you learned from this task.", "teachIntro");
  }

  function win(source) {
    const stars = addStar();
    const rewardBox = el("div", null, "rescueReward");
    const trophy = el("div", stars === 3 ? "🧢" : "🎉", "rescueWinIcon");
    const starText = el("div", `⭐ ${stars} ${stars === 1 ? "star" : "stars"}`, "rescueStars");
    rewardBox.append(trophy, starText);

    if (stars === 3) {
      rewardBox.append(el("div", "🧢 New reward! Your pet got a cap!", "rescueCapBanner"));
    } else if (stars > 3) {
      rewardBox.append(el("div", "🧢 Cap unlocked", "rescueCapBanner"));
    } else {
      const left = 3 - stars;
      rewardBox.append(el("div", `${left} more ${left === 1 ? "star" : "stars"} to unlock your pet's cap`, "rescueNote"));
    }

    const proofNote = el("p", "Your task is still pending — give normal proof on the main list to tick it.", "rescueFoot");
    const blobBtn = el("button", "🫧 Play Blob Chase again", "rescueBtn rescueChaseBtn", startBlobChase);
    blobBtn.type = "button";
    const teachBtn = el("button", "🎓 Try Teach the Pet", "rescueBtn rescueTeachBtn", startTeach);
    teachBtn.type = "button";
    const doneBtn = el("button", "Back to tasks", "rescueBtn primary", close);
    doneBtn.type = "button";

    const heading = source === "teach" ? "Great teaching!" : "Kal Se popped!";
    const { bubble } = renderScreen(heading, [rewardBox, proofNote, blobBtn, teachBtn, doneBtn], localText("win", "Well done! Now finish the task and show me your proof."), "jump");
    speakRescue(bubble, "Well done! Now finish the task and show me your proof.", "win");
  }

  function bind() {
    const btn = document.getElementById("stuckBtn");
    if (btn && !btn.dataset.rescueBound) {
      btn.dataset.rescueBound = "1";
      btn.addEventListener("click", open);
    }
    updateBadge();
  }

  window.KalSeRescue = { open, close, getStars, hasCap, updateBadge };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
