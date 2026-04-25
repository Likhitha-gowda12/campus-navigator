"""Campus Academic Navigator — Complete Flask Application"""

from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import sqlite3, os, hashlib, json, re
from functools import wraps
from werkzeug.utils import secure_filename

try:
    import pdfplumber
    PDF_LIB = 'pdfplumber'
except ImportError:
    PDF_LIB = None

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    NLP_AVAILABLE = True
except ImportError:
    NLP_AVAILABLE = False

app = Flask(__name__)
app.secret_key = 'campus_nav_2024_secure_key'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
DB_PATH       = os.path.join(BASE_DIR, 'database.db')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ─── Database ──────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS user_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            credits INTEGER DEFAULT 0,
            courses_completed TEXT DEFAULT '[]',
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, file_path TEXT NOT NULL,
            file_name TEXT NOT NULL, extracted_text TEXT,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, question TEXT NOT NULL,
            answer TEXT NOT NULL,
            asked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)
init_db()

# ─── Helpers ───────────────────────────────────────────────────────────────────
def hp(p): return hashlib.sha256(p.encode()).hexdigest()

def login_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if 'user_id' not in session: return redirect(url_for('login'))
        return f(*a, **kw)
    return dec

def get_ud(uid):
    with get_db() as c:
        return c.execute('SELECT * FROM user_data WHERE user_id=?', (uid,)).fetchone()

def extract_pdf(path):
    text = ""
    if PDF_LIB == 'pdfplumber':
        try:
            with pdfplumber.open(path) as pdf:
                for pg in pdf.pages:
                    t = pg.extract_text()
                    if t: text += t + "\n"
        except Exception as e:
            text = f"[Error reading PDF: {e}]"
    return text or "[No text could be extracted from this PDF]"

def combined_text(uid):
    with get_db() as c:
        docs = c.execute('SELECT extracted_text FROM documents WHERE user_id=?', (uid,)).fetchall()
    return "\n\n".join(d['extracted_text'] for d in docs if d['extracted_text'])

# ─── AI Chatbot ─────────────────────────────────────────────────────────────────
def chatbot(question, handbook, credits):
    q = question.lower()
    cr = credits

    # Intent: credits check
    if any(k in q for k in ['credit','how many','total credit','my credit','credits earned']):
        pct = min(round(cr/160*100), 100)
        return (f"📊 **Your Credit Summary**\n\n"
                f"• Credits earned: **{cr}** / 160\n"
                f"• Remaining for graduation: **{max(160-cr,0)}**\n"
                f"• Progress: **{pct}%**\n"
                f"• Elective unlock: {'✅ Eligible (100+ credits)' if cr>=100 else f'Need {100-cr} more credits'}\n"
                f"• Graduation: {'✅ Eligible!' if cr>=160 else f'Need {max(160-cr,0)} more credits'}")

    # Intent: eligibility
    if any(k in q for k in ['eligib','qualify','am i','can i graduate','can i take elective']):
        if cr >= 160:
            return (f"🎓 **Full Eligibility Status**\n\n"
                    f"✅ **Graduation Eligible** — {cr}/160 credits achieved!\n"
                    f"✅ **Elective Eligible** — All options are open to you.\n\n"
                    f"Congratulations! You may apply for graduation.")
        elif cr >= 100:
            return (f"📚 **Partial Eligibility**\n\n"
                    f"✅ **Elective Eligible** — {cr}/160 credits.\n"
                    f"❌ **Graduation** — Need {160-cr} more credits.\n\n"
                    f"You can choose electives now. Keep going!")
        else:
            return (f"⏳ **Not Yet Eligible**\n\n"
                    f"❌ **Electives** — Need {100-cr} more credits (min 100 required).\n"
                    f"❌ **Graduation** — Need {160-cr} more credits (min 160 required).\n\n"
                    f"Keep completing courses to unlock eligibility!")

    # Intent: electives
    if any(k in q for k in ['elective','optional course','free course','choose course']):
        if cr >= 100:
            return (f"📚 **Elective Status**\n\n"
                    f"✅ You have **{cr} credits** — elective selection is **unlocked**!\n\n"
                    f"Visit the **Electives Guide** page to browse all available elective courses.")
        else:
            return (f"🔒 **Elective Selection Locked**\n\n"
                    f"You currently have **{cr}/100** credits needed to unlock electives.\n"
                    f"Need **{100-cr} more credits** to unlock this feature.")

    # Intent: graduation
    if any(k in q for k in ['graduat','finish','degree','complete','convocation']):
        return (f"🏛️ **Graduation Requirements**\n\n"
                f"• Total credits required: **160**\n"
                f"• Your credits: **{cr}**\n"
                f"• Status: {'✅ **Eligible — Apply now!**' if cr>=160 else f'⏳ Need **{160-cr}** more credits'}\n\n"
                f"Ensure all core requirements and electives are satisfied before applying.")

    # Intent: prerequisites
    if any(k in q for k in ['prerequisite','pre-req','prereq','before taking','required course']):
        return ("📋 **Prerequisites**\n\nPrerequisites are courses you must complete before enrolling in advanced ones. "
                "Each course listing in your handbook specifies its prerequisites. "
                "Upload your handbook for course-specific details.")

    # Intent: GPA
    if any(k in q for k in ['gpa','grade point','grade average','score','marks']):
        return ("📈 **GPA Information**\n\nGPA is calculated on a 4.0 scale. "
                "Most programs require a minimum 2.0 GPA for academic standing. "
                "Some electives and graduate programs may require higher GPAs. "
                "Check your handbook for program-specific thresholds.")

    # Intent: semester / schedule
    if any(k in q for k in ['semester','term','schedule','timetable','when','deadline','calendar']):
        return ("📅 **Academic Calendar**\n\nEach semester typically allows 15–20 credits. "
                "Key dates include: registration, add/drop, midterms, finals, and graduation application deadlines. "
                "Upload your handbook to see specific dates for your institution.")

    # Intent: help
    if any(k in q for k in ['help','what can','how do','commands','features','what do you do']):
        return ("🤖 **What I Can Help With:**\n\n"
                "• 📊 **Credits** — Check your credit count and progress\n"
                "• ✅ **Eligibility** — Elective & graduation eligibility\n"
                "• 📚 **Electives** — Browse and unlock elective courses\n"
                "• 🎓 **Graduation** — Requirements and status\n"
                "• 📋 **Prerequisites** — Course requirements\n"
                "• 📈 **GPA** — Grade point info\n"
                "• 🔍 **Handbook Search** — Upload your PDF for smart search\n\n"
                "Try: *'Am I eligible for electives?'* or *'How many credits do I have?'*")

    # TF-IDF handbook search
    if handbook and len(handbook) > 300 and NLP_AVAILABLE:
        try:
            sents = [s.strip() for s in re.split(r'[.\n]', handbook) if 20 < len(s.strip()) < 400]
            if sents:
                vec  = TfidfVectorizer(stop_words='english', max_features=8000)
                mat  = vec.fit_transform([question] + sents)
                sims = cosine_similarity(mat[0:1], mat[1:]).flatten()
                top  = sims.argsort()[-5:][::-1]
                hits = [sents[i] for i in top if sims[i] > 0.07]
                if hits:
                    return "📖 **From your handbook:**\n\n" + " ".join(hits[:3])
        except: pass

    return ("🤔 I couldn't find a specific answer to that.\n\n"
            "**Try asking about:** credits · electives · eligibility · graduation · prerequisites · GPA · schedule\n\n"
            "📎 For richer answers, upload your academic handbook in the **Upload** section!")

# ─── Auth Routes ────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return redirect(url_for('dashboard') if 'user_id' in session else url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    err = None
    if request.method == 'POST':
        email = request.form.get('email','').strip()
        pwd   = request.form.get('password','')
        with get_db() as c:
            u = c.execute('SELECT * FROM users WHERE email=? AND password=?', (email, hp(pwd))).fetchone()
        if u:
            session['user_id'], session['user_name'] = u['id'], u['name']
            return redirect(url_for('dashboard'))
        err = "Invalid email or password."
    return render_template('login.html', error=err)

@app.route('/signup', methods=['GET','POST'])
def signup():
    err = None
    if request.method == 'POST':
        name  = request.form.get('name','').strip()
        email = request.form.get('email','').strip()
        pwd   = request.form.get('password','')
        if not all([name, email, pwd]):
            err = "All fields are required."
        elif len(pwd) < 6:
            err = "Password must be at least 6 characters."
        else:
            try:
                with get_db() as c:
                    c.execute('INSERT INTO users(name,email,password) VALUES(?,?,?)', (name, email, hp(pwd)))
                    uid = c.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()['id']
                    c.execute('INSERT INTO user_data(user_id,credits,courses_completed) VALUES(?,0,?)', (uid,'[]'))
                session['user_id'], session['user_name'] = uid, name
                return redirect(url_for('dashboard'))
            except sqlite3.IntegrityError:
                err = "Email already registered. Please login."
    return render_template('signup.html', error=err)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─── App Routes ─────────────────────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    uid = session['user_id']
    ud  = get_ud(uid)
    with get_db() as c:
        rq = c.execute('SELECT * FROM queries WHERE user_id=? ORDER BY asked_at DESC LIMIT 5', (uid,)).fetchall()
        dc = c.execute('SELECT COUNT(*) as n FROM documents WHERE user_id=?', (uid,)).fetchone()['n']
    cr      = ud['credits'] if ud else 0
    courses = json.loads(ud['courses_completed']) if ud and ud['courses_completed'] else []
    return render_template('dashboard.html',
        credits=cr, courses=courses,
        progress_pct=min(round(cr/160*100),100),
        elective_eligible=(cr>=100), grad_eligible=(cr>=160),
        recent_queries=rq, doc_count=dc,
        remaining=max(160-cr,0), course_count=len(courses))

@app.route('/upload', methods=['GET','POST'])
@login_required
def upload():
    uid = session['user_id']
    msg = err = None
    if request.method == 'POST':
        f = request.files.get('pdf_file')
        if not f or f.filename == '':
            err = "No file selected."
        elif not f.filename.lower().endswith('.pdf'):
            err = "Only PDF files are allowed."
        else:
            udir = os.path.join(UPLOAD_FOLDER, str(uid))
            os.makedirs(udir, exist_ok=True)
            fn = secure_filename(f.filename)
            fp = os.path.join(udir, fn)
            f.save(fp)
            text = extract_pdf(fp)
            with get_db() as c:
                c.execute('INSERT INTO documents(user_id,file_path,file_name,extracted_text) VALUES(?,?,?,?)',
                          (uid, fp, fn, text))
            msg = f"'{fn}' uploaded and processed successfully!"
    with get_db() as c:
        docs = c.execute('SELECT * FROM documents WHERE user_id=? ORDER BY uploaded_at DESC', (uid,)).fetchall()
    return render_template('upload.html', message=msg, error=err, documents=docs)

@app.route('/delete_doc/<int:did>', methods=['POST'])
@login_required
def delete_doc(did):
    uid = session['user_id']
    with get_db() as c:
        doc = c.execute('SELECT * FROM documents WHERE id=? AND user_id=?', (did, uid)).fetchone()
        if doc:
            try: os.remove(doc['file_path'])
            except: pass
            c.execute('DELETE FROM documents WHERE id=?', (did,))
    return redirect(url_for('upload'))

@app.route('/chat')
@login_required
def chat():
    uid = session['user_id']
    ud  = get_ud(uid)
    with get_db() as c:
        history = c.execute('SELECT * FROM queries WHERE user_id=? ORDER BY asked_at DESC LIMIT 30', (uid,)).fetchall()
    return render_template('chat.html', history=history, credits=ud['credits'] if ud else 0)

@app.route('/api/chat', methods=['POST'])
@login_required
def api_chat():
    uid  = session['user_id']
    data = request.get_json()
    q    = (data.get('question') or '').strip()
    if not q: return jsonify(error='Empty question'), 400
    ud  = get_ud(uid)
    cr  = ud['credits'] if ud else 0
    ans = chatbot(q, combined_text(uid), cr)
    with get_db() as c:
        c.execute('INSERT INTO queries(user_id,question,answer) VALUES(?,?,?)', (uid, q, ans))
    return jsonify(answer=ans, question=q)

@app.route('/credits', methods=['GET','POST'])
@login_required
def credits_page():
    uid = session['user_id']
    msg = None
    if request.method == 'POST':
        act = request.form.get('action')
        if act == 'update_credits':
            try:
                nc = max(0, min(int(request.form.get('credits', 0)), 999))
                ud = get_ud(uid)
                with get_db() as c:
                    if ud:
                        c.execute('UPDATE user_data SET credits=? WHERE user_id=?', (nc, uid))
                    else:
                        c.execute('INSERT INTO user_data(user_id,credits,courses_completed) VALUES(?,?,?)', (uid,nc,'[]'))
                msg = f"✅ Credits updated to {nc}."
            except: msg = "❌ Invalid credit value."
        elif act == 'add_course':
            cn = request.form.get('course_name','').strip()
            cc = max(1, min(int(request.form.get('course_credits', 3) or 3), 12))
            if cn:
                ud = get_ud(uid)
                courses = json.loads(ud['courses_completed']) if ud else []
                courses.append({'name': cn, 'credits': cc})
                total = sum(x['credits'] for x in courses)
                with get_db() as c:
                    if ud:
                        c.execute('UPDATE user_data SET courses_completed=?,credits=? WHERE user_id=?',
                                  (json.dumps(courses), total, uid))
                    else:
                        c.execute('INSERT INTO user_data(user_id,credits,courses_completed) VALUES(?,?,?)',
                                  (uid, total, json.dumps(courses)))
                msg = f"✅ '{cn}' added ({cc} credits)."
        elif act == 'remove_course':
            idx = int(request.form.get('idx', -1))
            ud  = get_ud(uid)
            if ud:
                courses = json.loads(ud['courses_completed'])
                if 0 <= idx < len(courses): courses.pop(idx)
                total = sum(x['credits'] for x in courses)
                with get_db() as c:
                    c.execute('UPDATE user_data SET courses_completed=?,credits=? WHERE user_id=?',
                              (json.dumps(courses), total, uid))
                msg = "✅ Course removed."
    ud      = get_ud(uid)
    cr      = ud['credits'] if ud else 0
    courses = json.loads(ud['courses_completed']) if ud and ud['courses_completed'] else []
    return render_template('credits.html',
        credits=cr, courses=courses,
        progress_pct=min(round(cr/160*100),100),
        remaining=max(160-cr,0), message=msg)

@app.route('/electives')
@login_required
def electives():
    uid = session['user_id']
    ud  = get_ud(uid)
    cr  = ud['credits'] if ud else 0
    ht  = combined_text(uid)
    lst = []
    if ht and NLP_AVAILABLE:
        for ln in ht.split('\n'):
            l = ln.strip()
            if any(k in l.lower() for k in ['elective','optional','choose']) and 10 < len(l) < 220:
                lst.append(l)
        lst = list(dict.fromkeys(lst))[:12]
    if not lst:
        lst = [
            "Advanced Data Structures (CS401) — 3 credits",
            "Machine Learning Fundamentals (CS450) — 3 credits",
            "Web Development Technologies (CS430) — 3 credits",
            "Cloud Computing Essentials (CS460) — 3 credits",
            "Human-Computer Interaction (CS440) — 3 credits",
            "Network Security (CS470) — 3 credits",
            "Database Management Systems (CS420) — 3 credits",
            "Software Engineering Practices (CS480) — 3 credits",
            "Artificial Intelligence (CS490) — 3 credits",
            "Mobile App Development (CS435) — 3 credits",
            "Computer Vision (CS455) — 3 credits",
            "Natural Language Processing (CS465) — 3 credits",
        ]
    return render_template('electives.html', credits=cr, eligible=(cr>=100), electives=lst)

@app.route('/eligibility')
@login_required
def eligibility():
    uid     = session['user_id']
    ud      = get_ud(uid)
    cr      = ud['credits'] if ud else 0
    courses = json.loads(ud['courses_completed']) if ud and ud['courses_completed'] else []
    return render_template('eligibility.html',
        credits=cr, courses=courses,
        elective_eligible=(cr>=100), grad_eligible=(cr>=160),
        progress_pct=min(round(cr/160*100),100),
        elective_pct=min(round(cr/100*100),100),
        remaining_grad=max(160-cr,0),
        remaining_elective=max(100-cr,0))

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
