import os
import sqlite3
import requests
import datetime
import json
from flask import Flask, session, redirect, request, render_template_string, flash, url_for

# ==========================================
# ⚙️ إعدادات الموقع (عدلها ببياناتك)
# ==========================================
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "hassan_super_secret_key")

# بيانات ديسكورد (هاتها من Discord Developer Portal)
DISCORD_CLIENT_ID = "1463017494292856973"
DISCORD_CLIENT_SECRET = "SFnqapBKwLuqgfty4m-kWG4AppSp-Bcn"
# ملحوظة: بعد الرفع غير الرابط ده لرابط موقعك الجديد + /callback
DISCORD_REDIRECT_URI = "http://127.0.0.1:5000/callback" 
WEBHOOK_URL = "https://discord.com/api/webhooks/1463018388648493057/tp9QHFXqUk0WC2sI4N4UNvwvw7nmKi4EpTiWGjs9kUUpp3QtcwzbfwrTh4kk3fiwyd6O"

# اسم قاعدة البيانات
DB_NAME = "victoria.db"

# ==========================================
# 🎨 تصميم الموقع (HTML & CSS)
# ==========================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Victoria Support 🛡️</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        :root { --bg-dark: #202225; --bg-card: #2f3136; --discord-blue: #5865F2; }
        body { background-color: var(--bg-dark); color: #fff; font-family: 'Segoe UI', Tahoma, sans-serif; }
        .navbar { background-color: #202225; border-bottom: 2px solid var(--discord-blue); }
        .card { background-color: var(--bg-card); border: none; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
        .btn-discord { background-color: var(--discord-blue); color: white; font-weight: bold; }
        .btn-discord:hover { background-color: #4752c4; color: white; }
        .chat-box { height: 400px; overflow-y: auto; background-color: #36393f; padding: 15px; border-radius: 8px; }
        .msg { padding: 10px; margin-bottom: 10px; border-radius: 8px; max-width: 80%; }
        .msg-me { background-color: var(--discord-blue); margin-right: auto; border-radius: 15px 15px 0 15px; }
        .msg-other { background-color: #40444b; margin-left: auto; border-radius: 15px 15px 15px 0; }
        .avatar { width: 30px; height: 30px; border-radius: 50%; margin-left: 10px; }
        /* Scrollbar */
        ::-webkit-scrollbar { width: 8px; }
        ::-webkit-scrollbar-track { background: #2f3136; }
        ::-webkit-scrollbar-thumb { background: #202225; border-radius: 4px; }
    </style>
</head>
<body>
    <nav class="navbar navbar-dark p-3 mb-4">
        <div class="container">
            <a class="navbar-brand fw-bold" href="/"><i class="fab fa-discord"></i> Victoria Support</a>
            {% if session.get('user_id') %}
                <div class="d-flex align-items-center">
                    <img src="{{ session.get('avatar') }}" class="avatar">
                    <span class="ms-2 fw-bold">{{ session.get('username') }}</span>
                    <a href="/logout" class="btn btn-sm btn-danger ms-3">خروج</a>
                </div>
            {% endif %}
        </div>
    </nav>

    <div class="container">
        {% for category, msg in get_flashed_messages(with_categories=true) %}
            <div class="alert alert-{{ category }}">{{ msg }}</div>
        {% endfor %}
        
        {% block content %}{% endblock %}
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        // Auto-scroll chat to bottom
        const chatBox = document.querySelector('.chat-box');
        if(chatBox) chatBox.scrollTop = chatBox.scrollHeight;
    </script>
</body>
</html>
"""

# ==========================================
# 🗄️ قاعدة البيانات والوظائف المساعدة
# ==========================================
def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        # جدول المستخدمين
        c.execute('''CREATE TABLE IF NOT EXISTS users 
                     (id INTEGER PRIMARY KEY, discord_id TEXT UNIQUE, username TEXT, avatar TEXT, 
                      email TEXT, password TEXT, role TEXT DEFAULT 'user')''')
        # جدول التذاكر
        c.execute('''CREATE TABLE IF NOT EXISTS tickets 
                     (id INTEGER PRIMARY KEY, owner_id INTEGER, category TEXT, status TEXT DEFAULT 'OPEN', 
                      claimed_by TEXT, created_at TEXT)''')
        # جدول الرسائل
        c.execute('''CREATE TABLE IF NOT EXISTS messages 
                     (id INTEGER PRIMARY KEY, ticket_id INTEGER, sender TEXT, content TEXT, timestamp TEXT)''')
        
        # حساب أدمن احتياطي (admin / admin)
        try:
            c.execute("INSERT INTO users (username, password, role, avatar) VALUES (?, ?, ?, ?)", 
                      ('admin', 'admin', 'admin', 'https://cdn.discordapp.com/embed/avatars/0.png'))
        except: pass

def send_discord_log(content, files=None):
    """إرسال اللوجات للويب هوك"""
    try:
        data = {"content": content}
        requests.post(WEBHOOK_URL, data=data, files=files)
    except Exception as e:
        print(f"Webhook Error: {e}")

# ==========================================
# 🌐 الصفحات (Routes)
# ==========================================

@app.route('/')
def home():
    if 'user_id' not in session: return redirect('/login')
    
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    # الأدمن يشوف كل التذاكر، العضو يشوف بتاعته بس
    if session.get('role') == 'admin':
        tickets = c.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
    else:
        tickets = c.execute("SELECT * FROM tickets WHERE owner_id=? ORDER BY id DESC", (session['user_id'],)).fetchall()
    conn.close()

    content = """
    {% extends "base" %}
    {% block content %}
    <div class="row">
        <div class="col-md-4 mb-3">
            <div class="card p-4 text-center">
                <h4 class="mb-4">🎫 فتح تذكرة جديدة</h4>
                <form action="/create_ticket" method="POST">
                    <button name="category" value="MEN" class="btn btn-outline-info w-100 mb-2 p-3 fw-bold"><i class="fas fa-male"></i> قسم الرجال</button>
                    <button name="category" value="WOMEN" class="btn btn-outline-danger w-100 mb-2 p-3 fw-bold"><i class="fas fa-female"></i> قسم البنات</button>
                    <button name="category" value="ADMIN" class="btn btn-outline-warning w-100 p-3 fw-bold"><i class="fas fa-shield-alt"></i> شكوى إدارية</button>
                </form>
            </div>
        </div>
        <div class="col-md-8">
            <div class="card p-4">
                <h4 class="mb-3">قائمة التذاكر ({{ tickets|length }})</h4>
                {% if tickets %}
                    {% for t in tickets %}
                    <div class="d-flex justify-content-between align-items-center bg-dark p-3 mb-2 rounded border border-secondary">
                        <div>
                            <span class="badge {% if t['status']=='OPEN' %}bg-success{% elif t['status']=='CLOSED' %}bg-danger{% else %}bg-warning{% endif %}">{{ t['status'] }}</span>
                            <span class="fw-bold ms-2">#{{ t['id'] }} - {{ t['category'] }}</span>
                            <div class="small text-muted mt-1"><i class="far fa-clock"></i> {{ t['created_at'] }}</div>
                        </div>
                        <a href="/ticket/{{ t['id'] }}" class="btn btn-primary btn-sm">عرض <i class="fas fa-arrow-left"></i></a>
                    </div>
                    {% endfor %}
                {% else %}
                    <p class="text-muted text-center">لا توجد تذاكر حالياً.</p>
                {% endif %}
            </div>
        </div>
    </div>
    {% endblock %}
    """
    return render_template_string(HTML_TEMPLATE.replace('{% block content %}{% endblock %}', content), tickets=tickets)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # دخول عادي (ايميل وباسورد)
        username = request.form.get('username')
        password = request.form.get('password')
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password)).fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['avatar'] = user['avatar']
            send_discord_log(f"🟢 **تسجيل دخول:** العضو `{user['username']}` دخل الموقع.")
            return redirect('/')
        else:
            flash('بيانات خطأ!', 'danger')

    # رابط الديسكورد
    discord_url = f"https://discord.com/api/oauth2/authorize?client_id={DISCORD_CLIENT_ID}&redirect_uri={DISCORD_REDIRECT_URI}&response_type=code&scope=identify"
    
    content = """
    {% extends "base" %}
    {% block content %}
    <div class="row justify-content-center mt-5">
        <div class="col-md-5 card p-5 text-center">
            <h3 class="mb-4">تسجيل الدخول</h3>
            <a href="{{ discord_url }}" class="btn btn-discord w-100 mb-3 p-2"><i class="fab fa-discord"></i> الدخول بحساب ديسكورد</a>
            <div class="text-muted mb-3">- أو -</div>
            <form method="POST">
                <input type="text" name="username" class="form-control mb-2 bg-dark text-white border-secondary" placeholder="اسم المستخدم">
                <input type="password" name="password" class="form-control mb-3 bg-dark text-white border-secondary" placeholder="كلمة المرور">
                <button class="btn btn-success w-100">دخول عادي</button>
            </form>
            <div class="mt-3"><a href="/signup" class="text-muted small">إنشاء حساب جديد</a></div>
        </div>
    </div>
    {% endblock %}
    """
    return render_template_string(HTML_TEMPLATE.replace('{% block content %}{% endblock %}', content), discord_url=discord_url)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        try:
            with sqlite3.connect(DB_NAME) as conn:
                conn.execute("INSERT INTO users (username, password, avatar) VALUES (?, ?, ?)", 
                             (username, password, "https://cdn.discordapp.com/embed/avatars/0.png"))
            flash('تم إنشاء الحساب بنجاح! سجل دخولك.', 'success')
            return redirect('/login')
        except:
            flash('اسم المستخدم موجود بالفعل.', 'danger')

    content = """
    {% extends "base" %}
    {% block content %}
    <div class="row justify-content-center mt-5">
        <div class="col-md-5 card p-5 text-center">
            <h3 class="mb-4">إنشاء حساب جديد</h3>
            <form method="POST">
                <input type="text" name="username" class="form-control mb-2 bg-dark text-white" placeholder="اسم المستخدم" required>
                <input type="password" name="password" class="form-control mb-3 bg-dark text-white" placeholder="كلمة المرور" required>
                <button class="btn btn-primary w-100">تسجيل</button>
            </form>
            <div class="mt-3"><a href="/login" class="text-muted small">لديك حساب بالفعل؟</a></div>
        </div>
    </div>
    {% endblock %}
    """
    return render_template_string(HTML_TEMPLATE.replace('{% block content %}{% endblock %}', content))

@app.route('/callback')
def discord_callback():
    code = request.args.get('code')
    if not code: return "No Code Provided", 400
    
    # 1. تبديل الكود بالتوكن
    data = {
        'client_id': DISCORD_CLIENT_ID,
        'client_secret': DISCORD_CLIENT_SECRET,
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': DISCORD_REDIRECT_URI
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    r = requests.post('https://discord.com/api/oauth2/token', data=data, headers=headers)
    token_data = r.json()
    
    if 'access_token' not in token_data:
        return f"Error getting token: {token_data}", 400
        
    # 2. جلب بيانات المستخدم
    access_token = token_data['access_token']
    user_r = requests.get('https://discord.com/api/users/@me', headers={'Authorization': f'Bearer {access_token}'})
    user_data = user_r.json()
    
    d_id = user_data['id']
    username = user_data['username']
    avatar = f"https://cdn.discordapp.com/avatars/{d_id}/{user_data['avatar']}.png" if user_data['avatar'] else "https://cdn.discordapp.com/embed/avatars/0.png"
    
    # 3. الحفظ في الداتابيس
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        exist = c.execute("SELECT * FROM users WHERE discord_id=?", (d_id,)).fetchone()
        
        if not exist:
            c.execute("INSERT INTO users (discord_id, username, avatar) VALUES (?, ?, ?)", (d_id, username, avatar))
            user_id = c.lastrowid
            role = 'user'
        else:
            # تحديث الصورة والاسم لو تغيروا
            c.execute("UPDATE users SET username=?, avatar=? WHERE discord_id=?", (username, avatar, d_id))
            user_id = exist[0] # ID from DB
            role = exist[6]    # Role column
            
    session['user_id'] = user_id
    session['username'] = username
    session['role'] = role
    session['avatar'] = avatar
    
    send_discord_log(f"👋 **دخول ديسكورد:** `{username}` سجل دخوله للموقع.")
    return redirect('/')

@app.route('/create_ticket', methods=['POST'])
def create_ticket():
    if 'user_id' not in session: return redirect('/login')
    category = request.form.get('category')
    
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute("INSERT INTO tickets (owner_id, category, created_at) VALUES (?, ?, ?)", 
                  (session['user_id'], category, datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))
        tid = c.lastrowid
        
    send_discord_log(f"🆕 **تذكرة جديدة #{tid}:** العضو `{session['username']}` فتح تذكرة في قسم `{category}`")
    return redirect('/')

@app.route('/ticket/<int:tid>', methods=['GET', 'POST'])
def ticket_detail(tid):
    if 'user_id' not in session: return redirect('/login')
    
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    # إرسال رسالة
    if request.method == 'POST':
        content = request.form.get('content')
        if content:
            c.execute("INSERT INTO messages (ticket_id, sender, content, timestamp) VALUES (?, ?, ?, ?)", 
                      (tid, session['username'], content, datetime.datetime.now().strftime("%H:%M")))
            conn.commit()
            send_discord_log(f"💬 **رد في تذكرة #{tid}:**\n**{session['username']}:** {content}")

    # الأكشن (Claim / Close)
    action = request.args.get('action')
    if action:
        ticket_check = c.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
        
        # Claim (للأدمن فقط)
        if action == 'claim' and session.get('role') == 'admin':
            c.execute("UPDATE tickets SET status='CLAIMED', claimed_by=? WHERE id=?", (session['username'], tid))
            conn.commit()
            send_discord_log(f"✋ **استلام:** الأدمن `{session['username']}` استلم التذكرة #{tid}")
            return redirect(f'/ticket/{tid}')
            
        # Close (للأدمن أو صاحب التذكرة)
        elif action == 'close':
            if session.get('role') == 'admin' or session['user_id'] == ticket_check['owner_id']:
                c.execute("UPDATE tickets SET status='CLOSED' WHERE id=?", (tid,))
                conn.commit()
                
                # إنشاء ملف الترانسكريبت
                msgs = c.execute("SELECT * FROM messages WHERE ticket_id=?", (tid,)).fetchall()
                log_text = f"--- Transcript Ticket #{tid} ---\nOwner: {ticket_check['owner_id']}\nCategory: {ticket_check['category']}\nClosed By: {session['username']}\n----------------------------\n\n"
                for m in msgs:
                    log_text += f"[{m['timestamp']}] {m['sender']}: {m['content']}\n"
                
                # إرسال الملف للديسكورد
                files = {'file': (f'ticket-{tid}.txt', log_text)}
                send_discord_log(f"📕 **تم إغلاق التذكرة #{tid}** بواسطة `{session['username']}`.", files=files)
                return redirect('/')

    ticket = c.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
    messages = c.execute("SELECT * FROM messages WHERE ticket_id=?", (tid,)).fetchall()
    
    # منع الدخول لغير صاحب التذكرة أو الأدمن
    if session['role'] != 'admin' and session['user_id'] != ticket['owner_id']:
        return "غير مصرح لك بدخول هذه التذكرة", 403

    conn.close()
    
    content = """
    {% extends "base" %}
    {% block content %}
    <div class="card p-4">
        <div class="d-flex justify-content-between align-items-center mb-3 border-bottom border-secondary pb-3">
            <div>
                <h4 class="m-0">#{{ ticket['id'] }} - {{ ticket['category'] }}</h4>
                <div class="small text-muted">الحالة: {{ ticket['status'] }} {% if ticket['claimed_by'] %}| المستلم: {{ ticket['claimed_by'] }}{% endif %}</div>
            </div>
            <div>
                {% if ticket['status'] != 'CLOSED' %}
                    {% if session['role'] == 'admin' and ticket['status'] == 'OPEN' %}
                        <a href="?action=claim" class="btn btn-warning btn-sm fw-bold">✋ استلام</a>
                    {% endif %}
                    <a href="?action=close" class="btn btn-danger btn-sm" onclick="return confirm('إغلاق التذكرة نهائياً؟')">🔒 إغلاق</a>
                {% else %}
                    <button class="btn btn-secondary btn-sm" disabled>مغلقة</button>
                {% endif %}
            </div>
        </div>
        
        <div class="chat-box mb-3">
            {% for msg in messages %}
                <div class="d-flex w-100">
                    <div class="msg text-white {% if msg['sender']==session['username'] %}msg-me{% else %}msg-other{% endif %}">
                        <div class="small text-white-50 mb-1">{{ msg['sender'] }} <span class="ms-2" style="font-size:0.7em">{{ msg['timestamp'] }}</span></div>
                        {{ msg['content'] }}
                    </div>
                </div>
            {% endfor %}
        </div>
        
        {% if ticket['status'] != 'CLOSED' %}
        <form method="POST" class="d-flex gap-2">
            <input type="text" name="content" class="form-control bg-dark text-white border-secondary" placeholder="اكتب ردك هنا..." required autocomplete="off">
            <button class="btn btn-discord"><i class="fas fa-paper-plane"></i></button>
        </form>
        {% else %}
            <div class="alert alert-danger text-center m-0">⛔ هذه التذكرة مغلقة ولا يمكن الرد عليها.</div>
        {% endif %}
    </div>
    {% endblock %}
    """
    return render_template_string(HTML_TEMPLATE.replace('{% block content %}{% endblock %}', content), ticket=ticket, messages=messages)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ==========================================
# 🚀 تشغيل التطبيق (للاستضافة وللجهاز)
# ==========================================
if __name__ == '__main__':
    init_db()
    # السطر ده هو اللي بيحل مشكلة الـ Port في ريندر وبايثون اني وير
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)