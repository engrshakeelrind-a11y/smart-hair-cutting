import streamlit as st
from streamlit_autorefresh import st_autorefresh
import firebase_admin
from firebase_admin import credentials, firestore
from google.api_core.exceptions import AlreadyExists
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo

# =========================================================
# PAGE CONFIG & STYLE
# =========================================================
st.set_page_config(page_title="Smart Hair Cutting | Premium Barber", page_icon="💈", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Playfair+Display:wght@500;600;700;800&display=swap');
.stApp {background: radial-gradient(ellipse at 50% -15%, #4a3820 0%, transparent 45%), linear-gradient(135deg,#090909 0%,#171511 48%,#090909 100%); color:#f4efe5;}
.block-container {max-width:1450px; padding-top:1.5rem;}
h1,h2,h3,h4,p,label,.stMarkdown {color:#f4efe5;}
.hero {padding:52px 22px; border:1px solid rgba(216,184,121,.65); border-radius:24px; text-align:center; background:linear-gradient(90deg,rgba(8,8,8,.94),rgba(8,8,8,.55),rgba(8,8,8,.92)),url('https://images.unsplash.com/photo-1503951914875-452162b0f3f1?auto=format&fit=crop&w=1800&q=85'); background-size:cover;background-position:center;box-shadow:0 22px 65px rgba(0,0,0,.48);}
.hero-kicker {color:#f2dfb4;letter-spacing:5px;font-size:11px;font-weight:800;}
.hero h1 {font-family:'Playfair Display',Georgia,serif;color:#f3d99f;font-size:clamp(30px,5vw,58px);letter-spacing:2px;margin:12px 0;}
.hero-subtitle {color:#f3eee4;letter-spacing:1.2px;}
.hero-barber {color:#e7c98e;font-size:25px;font-weight:700;margin-top:20px;}
.panel {background:linear-gradient(145deg,rgba(39,35,28,.96),rgba(19,18,16,.98));border:1px solid rgba(216,184,121,.38);border-radius:18px;padding:18px;margin:8px 0 16px;}
.metric {background:linear-gradient(145deg,#2a241a,#171512);border:1px solid rgba(216,184,121,.45);border-radius:14px;padding:16px;text-align:center;margin:5px 0;}
.metric strong {color:#f0d59d;font-size:22px;font-family:Georgia,serif;}
div.stButton > button {border:1px solid #e6c98e;border-radius:10px;font-weight:800;}
.stButton > button[kind="primary"] {background:linear-gradient(105deg,#98733b,#f0d59a,#b38b4c);color:#17120a;}
[data-testid="stTextInput"] input,[data-testid="stSelectbox"] div,[data-testid="stDateInput"] input {background:#111820;color:white;}
.footer {margin-top:30px;padding:25px;text-align:center;border-top:1px solid rgba(216,184,121,.35);}
.footer-brand {color:#e8cc91;font-family:Georgia,serif;font-size:23px;}
</style>
""", unsafe_allow_html=True)

# =========================================================
# FIREBASE CONNECTION - SECRETS ONLY (NO KEY FILE IN GITHUB)
# =========================================================
PROJECT_ID = "smart-hair-cutting"
TIMEZONE = ZoneInfo("Asia/Karachi")
BARBER_NAME = "Abdullah Sasoli"
ALL_SLOT_TIMES = ["10:00 AM", "11:00 AM", "12:00 PM", "02:00 PM", "03:00 PM", "04:00 PM", "05:00 PM", "06:00 PM", "07:00 PM", "08:00 PM", "09:00 PM"]
FRIDAY_SLOT_TIMES = ["10:00 AM", "11:00 AM", "12:00 PM"]
RECORD_RETENTION_DAYS = 30

@st.cache_resource(show_spinner="Firebase se connection ho raha hai...")
def get_db():
    firebase_config = dict(st.secrets["firebase"])
    firebase_config.setdefault("project_id", PROJECT_ID)
    if not firebase_admin._apps:
        cred = credentials.Certificate(firebase_config)
        firebase_admin.initialize_app(cred, {"projectId": PROJECT_ID})
    return firestore.client()

try:
    db = get_db()
except Exception as exc:
    st.error("Firebase connection nahi ho saka. Streamlit Cloud ke Secrets mein Firebase credentials check karein.")
    st.code(str(exc))
    st.stop()

try:
    ADMIN_PIN = str(st.secrets["admin_pin"])
except Exception:
    st.error("Admin PIN set nahi hai. Streamlit Secrets mein admin_pin add karein.")
    st.stop()

# =========================================================
# DATE / SLOT HELPERS
# =========================================================
def get_today():
    return datetime.now(TIMEZONE).date()

def get_date_key():
    return str(get_today())

def get_slot_time(number):
    number = int(number)
    if number < 1 or number > len(ALL_SLOT_TIMES):
        return "Unavailable"
    return ALL_SLOT_TIMES[number - 1]

def get_daily_limit():
    return len(FRIDAY_SLOT_TIMES) if get_today().weekday() == 4 else len(ALL_SLOT_TIMES)

def format_slot_choice(number):
    return f"SLOT {int(number):02d}  ·  {get_slot_time(number)}  ·  + خالی وقت"

def is_day_off(date_key=None):
    date_key = date_key or get_date_key()
    snap = db.collection("shop_days").document(date_key).get()
    return bool(snap.exists and (snap.to_dict() or {}).get("day_off"))

def get_slot_choices():
    if is_day_off():
        return []
    now = datetime.now(TIMEZONE)
    choices = []
    for number in range(1, len(ALL_SLOT_TIMES) + 1):
        if now.weekday() == 4 and number > len(FRIDAY_SLOT_TIMES):
            continue
        slot_clock = datetime.strptime(get_slot_time(number), "%I:%M %p").time()
        slot_dt = datetime.combine(now.date(), slot_clock, tzinfo=TIMEZONE)
        if slot_dt > now:
            snap = db.collection("appointments").document(f"{get_date_key()}_{number}").get()
            if not snap.exists:
                choices.append(number)
    return choices

# =========================================================
# QUEUE DISPLAY
# =========================================================
def show_queue():
    date_key = get_date_key()
    if is_day_off(date_key):
        return "<div style='background:#7f1d1d;border:2px solid #fecaca;border-radius:16px;padding:28px;text-align:center;color:white'><div style='font-size:40px'>🔴</div><h2 style='color:white'>آج دکان بند ہے</h2><b>استاد عبداللہ آج چھٹی پر ہیں۔</b><p>آج نئی بکنگ دستیاب نہیں ہے</p></div>"
    limit = get_daily_limit()
    counts = {"Completed": 0, "Booked": 0, "In Progress": 0, "Available": 0}
    cards = []
    def card(number, label, status, fg, bg, icon, is_break=False):
        badge = "☕" if is_break else f"{number:02d}"
        subtitle = "NAMAZ & MEAL BREAK" if is_break else "APPOINTMENT SLOT"
        return f"<div style='background:#171b22;border:1px solid #303744;border-radius:13px;padding:13px;display:flex;align-items:center;justify-content:space-between;gap:10px;color:#f8fafc'><div style='display:flex;gap:12px;align-items:center'><b style='background:#282e38;padding:10px;border-radius:10px;color:#f5d58a'>{badge}</b><div><b>{label}</b><div style='font-size:11px;color:#d5dbe5'>{subtitle}</div></div></div><b style='white-space:nowrap;border-radius:20px;padding:6px 10px;background:{bg};color:{fg};font-size:12px'>{icon} {status}</b></div>"
    for number in range(1, limit + 1):
        if number == 4:
            cards.append(card(None, "01:00 PM – 02:00 PM", "نماز اور کھانے کا وقفہ", "#fcd34d", "#3b2d13", "☕", True))
        snap = db.collection("appointments").document(f"{date_key}_{number}").get()
        if snap.exists:
            normalized = str((snap.to_dict() or {}).get("status", "Booked")).strip().lower()
            if normalized == "completed":
                status, fg, bg, icon = "مکمل", "#86efac", "#153326", "✓"; counts["Completed"] += 1
            elif normalized in ("in progress", "started", "in-progress"):
                status, fg, bg, icon = "جاری ہے", "#93c5fd", "#172d45", "●"; counts["In Progress"] += 1
            else:
                status, fg, bg, icon = "بک ہوچکا", "#fcd34d", "#3b2d13", "●"; counts["Booked"] += 1
        else:
            status, fg, bg, icon = "خالی وقت", "#86efac", "#153326", "+"; counts["Available"] += 1
        cards.append(card(number, get_slot_time(number), status, fg, bg, icon))
    if get_today().weekday() == 4:
        cards.append(card(None, "01:00 PM – 02:00 PM", "نماز اور کھانے کا وقفہ", "#fcd34d", "#3b2d13", "☕", True))
    summary = f"<div style='display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:7px;margin:12px 0'><div style='background:#171b22;padding:10px;text-align:center;border-radius:10px'><b style='color:#f5d58a;font-size:22px'>{limit}</b><div>TOTAL</div></div><div style='background:#171b22;padding:10px;text-align:center;border-radius:10px'><b style='color:#86efac;font-size:22px'>{counts['Completed']}</b><div>COMPLETED</div></div><div style='background:#171b22;padding:10px;text-align:center;border-radius:10px'><b style='color:#fcd34d;font-size:22px'>{counts['Booked']+counts['In Progress']}</b><div>BOOKED</div></div><div style='background:#171b22;padding:10px;text-align:center;border-radius:10px'><b style='color:#86efac;font-size:22px'>{counts['Available']}</b><div>AVAILABLE</div></div></div>"
    return f"<div style='font-family:Arial;background:#10141b;border:1px solid #303744;border-radius:18px;padding:15px;color:#f8fafc'><div style='display:flex;justify-content:space-between;flex-wrap:wrap'><div><b style='font-size:18px;color:#f5d58a'>💈 TODAY'S QUEUE</b><div style='font-size:12px;color:#e0e6ef'>{date_key} · Abdullah Sasoli</div></div><span style='font-size:11px;background:#242b36;padding:7px;border-radius:20px'>LIVE DAILY STATUS</span></div>{summary}<div style='display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px'>{''.join(cards)}</div><div style='text-align:center;color:#c4ccd8;font-size:11px;margin-top:12px'>Status updates · Pakistan Standard Time</div></div>"

# =========================================================
# BOOKING / CUSTOMER ACTIONS
# =========================================================
def booking_system(name, phone, number):
    name = (name or "").strip(); phone = (phone or "").strip()
    if not name or not phone or number is None:
        return "براہ کرم نام، موبائل نمبر اور وقت منتخب کریں۔"
    if not phone.isdigit() or len(phone) != 11:
        return "درست 11 ہندسوں کا موبائل نمبر درج کریں۔"
    today = get_today(); date_key = str(today); slot_number = int(number)
    if is_day_off(date_key):
        return "آج استاد عبداللہ چھٹی پر ہیں۔ بکنگ بند ہے۔"
    if slot_number < 1 or slot_number > len(ALL_SLOT_TIMES) or (today.weekday() == 4 and slot_number > len(FRIDAY_SLOT_TIMES)):
        return "یہ نمبر آج دستیاب نہیں ہے۔"
    slot_dt = datetime.combine(today, datetime.strptime(get_slot_time(slot_number), "%I:%M %p").time(), tzinfo=TIMEZONE)
    if slot_dt <= datetime.now(TIMEZONE):
        return "یہ وقت گزر چکا ہے۔ براہ کرم دوسرا وقت منتخب کریں۔"
    doc_id = f"{date_key}_{slot_number}"
    data = {"name": name, "phone": phone, "slot": slot_number, "time": get_slot_time(slot_number), "date": date_key, "barber": BARBER_NAME, "status": "Booked", "created_at": firestore.SERVER_TIMESTAMP}
    try:
        db.collection("appointments").document(doc_id).create(data)
        return f"مبارک ہو {name} صاحب!\nآپ کا بکنگ نمبر: {slot_number}\nآپ کا وقت: {get_slot_time(slot_number)}\nآپ کی بکنگ کامیابی سے محفوظ ہوگئی ہے۔"
    except AlreadyExists:
        return "معذرت! یہ وقت ابھی کسی دوسرے کسٹمر نے بک کرلیا ہے۔"
    except Exception as exc:
        return f"Booking Error: {exc}"

def find_customer_bookings(phone):
    phone = (phone or "").strip()
    if not phone.isdigit() or len(phone) != 11:
        return [], "براہ کرم درست 11 ہندسوں کا موبائل نمبر درج کریں۔"
    docs = db.collection("appointments").where("date", "==", get_date_key()).stream()
    found = []
    for doc in docs:
        data = doc.to_dict() or {}
        if str(data.get("phone", "")).strip() == phone:
            slot_no = int(data.get("slot", 0)); found.append((slot_no, data.get("time", get_slot_time(slot_no))))
    found.sort()
    return found, (f"آپ کی بکنگ مل گئی: {len(found)} slot(s)۔ صرف آپ کی اپنی بکنگ دکھائی گئی ہے۔" if found else "اس موبائل نمبر پر آج کوئی بکنگ نہیں ملی۔")

def customer_cancel_booking(phone, slot_number):
    phone = (phone or "").strip()
    if not phone.isdigit() or len(phone) != 11 or slot_number is None:
        return "براہ کرم اپنا درست موبائل نمبر درج کرکے اپنی بکنگ منتخب کریں۔"
    ref = db.collection("appointments").document(f"{get_date_key()}_{int(slot_number)}")
    snap = ref.get()
    if not snap.exists:
        return "یہ بکنگ موجود نہیں یا پہلے ہی منسوخ ہوچکی ہے۔"
    data = snap.to_dict() or {}
    if str(data.get("phone", "")).strip() != phone:
        return "موبائل نمبر اس بکنگ سے مطابقت نہیں رکھتا۔"
    own_slot = int(data.get("slot", slot_number)); own_time = data.get("time", get_slot_time(own_slot)); ref.delete()
    return f"آپ کی بکنگ منسوخ ہوگئی ہے۔ آپ کا Slot Number: {own_slot} | وقت: {own_time}۔"

# =========================================================
# ADMIN ACTIONS
# =========================================================
def admin_bookings():
    docs = db.collection("appointments").where("date", "==", get_date_key()).stream()
    rows = []
    for doc in docs:
        d = doc.to_dict() or {}
        rows.append({"Number": d.get("slot", 0), "Customer": d.get("name", ""), "Phone": d.get("phone", ""), "Time": d.get("time", ""), "Status": d.get("status", ""), "Document ID": doc.id})
    rows.sort(key=lambda r: r["Number"])
    return rows

def admin_booking_history(requested_date):
    key = requested_date.strftime("%Y-%m-%d")
    docs = db.collection("appointments").where("date", "==", key).stream()
    rows = []
    for doc in docs:
        d = doc.to_dict() or {}
        rows.append({"Number": d.get("slot", 0), "Customer": d.get("name", ""), "Phone": d.get("phone", ""), "Time": d.get("time", ""), "Status": d.get("status", "")})
    rows.sort(key=lambda r: r["Number"])
    return rows

def update_booking_status(booking_id, new_status):
    if not booking_id: return "براہ کرم پہلے کسٹمر کی بکنگ منتخب کریں۔"
    ref = db.collection("appointments").document(booking_id); snap = ref.get()
    if not snap.exists: return "بکنگ نہیں ملی۔"
    ref.update({"status": new_status})
    return "✂️ حجامت شروع ہوگئی ہے۔" if new_status == "In Progress" else "✅ حجامت مکمل ہوگئی ہے۔ اگلے کسٹمر کی باری ہے۔"

def admin_cancel_booking(booking_id):
    if not booking_id: return "براہ کرم منسوخ کرنے کے لیے بکنگ منتخب کریں۔"
    ref = db.collection("appointments").document(booking_id); snap = ref.get()
    if not snap.exists: return "بکنگ نہیں ملی۔"
    d = snap.to_dict() or {}; slot_no = int(d.get("slot", 0)); slot_time = d.get("time", get_slot_time(slot_no)); customer = d.get("name", "Customer")
    ref.delete()
    return f"منسوخ شدہ بکنگ: Customer {customer} | Slot {slot_no} | {slot_time}"

def admin_day_off():
    key = get_date_key(); ref = db.collection("shop_days").document(key); snap = ref.get()
    if snap.exists and (snap.to_dict() or {}).get("day_off"):
        ref.set({"day_off": False, "date": key, "barber": BARBER_NAME}); return "آج کی چھٹی ختم کردی گئی ہے۔ بکنگ دوبارہ کھولی گئی۔"
    ref.set({"day_off": True, "date": key, "barber": BARBER_NAME}); return "آج استاد عبداللہ کی چھٹی ہے۔ بکنگ بند کردی گئی ہے۔"

def admin_reset_today():
    key = get_date_key(); docs = list(db.collection("appointments").where("date", "==", key).stream())
    batch = db.batch()
    for doc in docs: batch.delete(doc.reference)
    if docs: batch.commit()
    db.collection("shop_days").document(key).set({"date": key, "day_off": False, "barber": BARBER_NAME, "reset_at": firestore.SERVER_TIMESTAMP})
    return f"آج کا مکمل Reset کامیاب ہوگیا۔ {len(docs)} بکنگ/Completed records صاف کردیئے گئے۔ آج کے صرف آئندہ اوقات دوبارہ دستیاب ہیں۔"

def cleanup_old_records():
    cutoff = str(get_today() - timedelta(days=RECORD_RETENTION_DAYS)); counts = {}
    for collection_name in ("appointments", "shop_days"):
        old_docs = db.collection(collection_name).where("date", "<", cutoff).stream()
        batch = db.batch(); count = 0; deleted = 0
        for doc in old_docs:
            batch.delete(doc.reference); count += 1; deleted += 1
            if count == 400:
                batch.commit(); batch = db.batch(); count = 0
        if count: batch.commit()
        counts[collection_name] = deleted
    return f"صفائی مکمل: 30 دن سے پرانے ریکارڈ حذف ہوگئے۔ Appointments: {counts['appointments']}, Shop days: {counts['shop_days']} | Cut-off: {cutoff}"

# Existing app performed cleanup at launch. In Streamlit, this runs once per server process.
@st.cache_resource
def run_startup_cleanup_once():
    try:
        return cleanup_old_records()
    except Exception as exc:
        return f"Startup cleanup error: {exc}"

startup_cleanup_status = run_startup_cleanup_once()

# =========================================================
# PAGE CONTENT
# =========================================================
st_autorefresh(interval=60 * 1000, key="live_queue_refresh")
st.markdown("""
<div class="hero">
<div class="hero-kicker">THE PREMIUM GROOMING EXPERIENCE</div>
<h1>SMART HAIR CUTTING</h1><div style="color:#d8b879;font-size:30px">━━━━━━━━</div>
<div class="hero-subtitle">LUXURY BARBER SHOP • ONLINE APPOINTMENTS</div>
<div class="hero-barber">استاد عبداللہ ساسولی</div>
<div class="hero-subtitle">Precision · Style · Excellence</div>
<div style="color:#f0dfbd;font-weight:800;margin-top:15px">App developer · Engineer Shakeel Ahmed</div>
<div style="color:#d4c5a8;font-size:12px;margin-top:7px">For Application development, WhatsApp <a href="https://wa.me/923337971575" style="color:#f3d99f;font-weight:800">03337971575</a></div>
</div>
""", unsafe_allow_html=True)

left, center, right = st.columns([1, 3, 1])
with left:
    st.image("https://images.unsplash.com/photo-1621605815971-fbc98d665033?auto=format&fit=crop&w=700&q=85", use_container_width=True)
    st.caption("PREMIUM BARBER")
with right:
    st.image("https://images.unsplash.com/photo-1599351431202-1e0f0137899a?auto=format&fit=crop&w=700&q=85", use_container_width=True)
    st.caption("STYLE & ELEGANCE")
with center:
    st.markdown("<div class='panel'><div style='text-align:center;color:#d8b879;letter-spacing:3px'>RESERVE YOUR MOMENT</div><h2 style='text-align:center'>Book Your Appointment</h2><p style='text-align:center'>اپنی سہولت کے مطابق آج کا وقت منتخب کریں</p></div>", unsafe_allow_html=True)
    m1, m2 = st.columns(2)
    with m1: st.markdown("<div class='metric'><strong>10:00 AM – 10:00 PM</strong><br><small>SHOP HOURS · 1 PM–2 PM BREAK</small></div>", unsafe_allow_html=True)
    with m2: st.markdown("<div class='metric'><strong>11 / 3</strong><br><small>WEEKDAY / FRIDAY APPOINTMENTS</small></div>", unsafe_allow_html=True)
    st.markdown(show_queue(), unsafe_allow_html=True)
    st.caption("دستیاب اوقات دیکھنے کے لیے نیچے Refresh دبائیں۔")
    if st.button("↻ REFRESH LIVE QUEUE & SLOTS", use_container_width=True): st.rerun()
    available = get_slot_choices()
    slot_labels = {n: format_slot_choice(n) for n in available}
    selected_slot = st.selectbox("TODAY'S AVAILABLE SLOTS — خالی وقت منتخب کریں", options=available, format_func=lambda x: slot_labels.get(x, str(x)), index=None, placeholder="ایک دستیاب وقت منتخب کریں")
    st.markdown("**اوپر دستیاب خالی وقت منتخب کریں، پھر اپنا نام اور موبائل نمبر درج کرکے بکنگ کنفرم کریں۔**")
    with st.form("booking_form"):
        customer_name = st.text_input("Customer Name | کسٹمر کا نام", placeholder="اپنا مکمل نام درج کریں")
        customer_phone = st.text_input("Mobile Number | موبائل نمبر", placeholder="03XXXXXXXXX", max_chars=11)
        submit_booking = st.form_submit_button("✂ CONFIRM MY BOOKING", use_container_width=True)
    if submit_booking:
        st.session_state["booking_result"] = booking_system(customer_name, customer_phone, selected_slot)
        st.rerun()
    if st.session_state.get("booking_result"):
        st.success(st.session_state["booking_result"])

st.markdown("<div class='footer'><div style='color:#d8b879;letter-spacing:3px'>CRAFTED WITH EXCELLENCE</div><div class='footer-brand'>SMART HAIR CUTTING</div><div style='color:#d4c5a8;font-size:12px'>Master Barber: Abdullah Sasoli</div><small>PREMIUM STYLE · PROFESSIONAL SERVICE · © 2026</small></div>", unsafe_allow_html=True)

st.divider()
st.markdown("<h2 style='text-align:center;color:#f0d59a'>✦ CUSTOMER BOOKING MANAGEMENT ✦</h2>", unsafe_allow_html=True)
with st.expander("Cancel My Booking | اپنی بکنگ منسوخ کریں", expanded=False):
    cancel_phone = st.text_input("Registered Mobile Number | رجسٹرڈ موبائل نمبر", max_chars=11, key="cancel_phone")
    if st.button("FIND MY BOOKING"):
        matches, msg = find_customer_bookings(cancel_phone)
        st.session_state["my_bookings"] = matches
        st.session_state["my_bookings_msg"] = msg
    if st.session_state.get("my_bookings_msg"):
        st.info(st.session_state["my_bookings_msg"])
    own_bookings = st.session_state.get("my_bookings", [])
    if own_bookings:
        own_slot = st.selectbox("Your Own Booked Slot | صرف آپ کی بکنگ", options=[x[0] for x in own_bookings], format_func=lambda n: f"Slot {n} · {dict(own_bookings)[n]}", key="own_slot")
        if st.button("CANCEL MY BOOKING"):
            st.session_state["customer_cancel_result"] = customer_cancel_booking(cancel_phone, own_slot)
            st.session_state["my_bookings"] = []
            st.rerun()
    if st.session_state.get("customer_cancel_result"):
        st.success(st.session_state["customer_cancel_result"])

st.markdown("<h2 style='text-align:center;color:#f0d59a'>✦ ADMIN CONTROL CENTER ✦</h2><p style='text-align:center;color:#bdb4a4'>AUTHORIZED ACCESS ONLY · ABDULLAH SASOLI</p>", unsafe_allow_html=True)
admin_pin_entered = st.text_input("Admin PIN", type="password", placeholder="Enter your secure Admin PIN", key="admin_pin_input")
if st.button("UNLOCK ADMIN CONTROL CENTER", type="primary"):
    st.session_state["admin_authenticated"] = (admin_pin_entered == ADMIN_PIN)
    if not st.session_state["admin_authenticated"]: st.error("غلط Admin PIN!")

if st.session_state.get("admin_authenticated", False):
    st.success("Admin access verified.")
    admin_tabs = st.tabs(["Today's Bookings", "Appointment Management", "Day Off / Reset", "Booking History", "30-Day Cleanup"])
    with admin_tabs[0]:
        if st.button("▤ LOAD TODAY'S BOOKINGS"):
            st.session_state["admin_rows"] = admin_bookings()
        rows = st.session_state.get("admin_rows", [])
        if rows:
            st.dataframe([{k:v for k,v in r.items() if k != "Document ID"} for r in rows], use_container_width=True, hide_index=True)
            st.write(f"TODAY'S TOTAL BOOKINGS: {len(rows)}")
        else:
            st.info("بکنگز دیکھنے کے لیے LOAD TODAY'S BOOKINGS دبائیں۔")
    with admin_tabs[1]:
        current_rows = admin_bookings()
        if current_rows:
            booking_ids = {f"Slot {r['Number']} — {r['Customer']} ({r['Time']})": r["Document ID"] for r in current_rows}
            selected_label = st.selectbox("Select Customer Booking", list(booking_ids.keys()))
            selected_id = booking_ids[selected_label]
            a, b = st.columns(2)
            with a:
                if st.button("✂ START HAIRCUT", use_container_width=True):
                    st.success(update_booking_status(selected_id, "In Progress")); st.rerun()
            with b:
                if st.button("✓ COMPLETE", use_container_width=True):
                    st.success(update_booking_status(selected_id, "Completed")); st.rerun()
            if st.button("✖ CANCEL BOOKING & FREE SLOT", use_container_width=True):
                st.warning(admin_cancel_booking(selected_id)); st.rerun()
        else: st.info("آج ابھی کوئی بکنگ موجود نہیں ہے۔")
    with admin_tabs[2]:
        st.warning("SHOP ON / OFF سے آج کی بکنگ بند یا دوبارہ کھولی جا سکتی ہے۔")
        if st.button("📴 SHOP ON / OFF", use_container_width=True):
            st.info(admin_day_off()); st.rerun()
        st.error("Reset کرنے سے آج کی تمام appointments مستقل حذف ہوجائیں گی۔")
        if st.checkbox("میں تصدیق کرتا/کرتی ہوں کہ آج کی تمام بکنگز حذف کرنی ہیں"):
            if st.button("RESET TODAY'S BOOKINGS / REOPEN SHOP"):
                st.warning(admin_reset_today()); st.rerun()
    with admin_tabs[3]:
        history_date = st.date_input("Select date for booking history", value=get_today(), max_value=get_today())
        if st.button("LOAD BOOKING HISTORY"):
            st.session_state["history_rows"] = admin_booking_history(history_date)
            st.session_state["history_date_label"] = str(history_date)
        if st.session_state.get("history_rows") is not None:
            hist = st.session_state.get("history_rows", [])
            st.write(f"{st.session_state.get('history_date_label','')} کی کل محفوظ بکنگز: {len(hist)}")
            if hist: st.dataframe(hist, use_container_width=True, hide_index=True)
            else: st.info("اس تاریخ کے لیے کوئی بکنگ نہیں ملی۔")
    with admin_tabs[4]:
        st.warning("یہ عمل appointments اور shop_days collections سے 30 دن سے پرانے records حذف کرتا ہے، بالکل آپ کے اصل Gradio app کی retention policy کے مطابق۔")
        if st.button("🧹 CLEAN RECORDS OLDER THAN 30 DAYS"):
            try: st.success(cleanup_old_records())
            except Exception as exc: st.error(f"Record cleanup error: {exc}")
        st.caption("Automatic cleanup بھی server کے ہر نئے start پر ایک مرتبہ چلتا ہے۔")
        st.code(startup_cleanup_status)
    if st.button("LOCK ADMIN PANEL"):
        st.session_state["admin_authenticated"] = False
        st.rerun()

st.caption("Pakistan Standard Time · Smart Hair Cutting")
