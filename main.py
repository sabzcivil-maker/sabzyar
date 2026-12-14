import os, sqlite3, uuid, json, time, shutil, csv, io
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi.responses import FileResponse, HTMLResponse

DB = os.getenv("DATABASE_PATH", "sabzyar.db")
FILES_DIR = os.getenv("FILES_DIR", "private_files")
MAX_PDF_BYTES = int(os.getenv("MAX_PDF_BYTES", str(20 * 1024 * 1024)))
os.makedirs(FILES_DIR, exist_ok=True)
SECRET = os.getenv("JWT_SECRET", "CHANGE_THIS_BEFORE_DEPLOYMENT")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "CHANGE_THIS_PASSWORD")
ALGORITHM = "HS256"
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
app = FastAPI(title="Sabzyar API", version="1.0.0+20")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS","http://localhost").split(","), allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, phone TEXT UNIQUE, name TEXT, created_at TEXT, active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS exams(id TEXT PRIMARY KEY, title TEXT, field TEXT, price INTEGER DEFAULT 0, is_paid INTEGER DEFAULT 0, duration INTEGER DEFAULT 60, published INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY, exam_id TEXT, body TEXT, options TEXT, answer INTEGER, explanation TEXT, clause TEXT, FOREIGN KEY(exam_id) REFERENCES exams(id));
        CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, user_id TEXT, exam_id TEXT, started_at TEXT, deadline TEXT, answers TEXT DEFAULT '{}', submitted INTEGER DEFAULT 0, score REAL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY, title TEXT, field TEXT, description TEXT, file_url TEXT, price INTEGER DEFAULT 0, published INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS note_files(id TEXT PRIMARY KEY, note_id TEXT, stored_name TEXT, original_name TEXT, size INTEGER, uploaded_at TEXT, FOREIGN KEY(note_id) REFERENCES notes(id));
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, user_id TEXT, item_type TEXT, item_id TEXT, amount INTEGER, status TEXT, gateway_ref TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS entitlements(id TEXT PRIMARY KEY, user_id TEXT, item_type TEXT, item_id TEXT, order_id TEXT);
        CREATE TABLE IF NOT EXISTS question_bookmarks(
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL, question_id TEXT NOT NULL,
            created_at TEXT NOT NULL, UNIQUE(user_id, question_id)
        );
        CREATE TABLE IF NOT EXISTS comprehensive_templates(
            id TEXT PRIMARY KEY, title TEXT NOT NULL, field TEXT NOT NULL,
            question_count INTEGER NOT NULL, duration INTEGER NOT NULL,
            published INTEGER DEFAULT 1, created_at TEXT NOT NULL
        );
        """)
        user_cols = [r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()]
        if "active" not in user_cols:
            c.execute("ALTER TABLE users ADD COLUMN active INTEGER DEFAULT 1")
        attempt_cols = [r["name"] for r in c.execute("PRAGMA table_info(attempts)").fetchall()]
        if "question_ids" not in attempt_cols:
            c.execute("ALTER TABLE attempts ADD COLUMN question_ids TEXT DEFAULT '[]'")
        qcols = [r["name"] for r in c.execute("PRAGMA table_info(questions)").fetchall()]
        if "topic" not in qcols: c.execute("ALTER TABLE questions ADD COLUMN topic TEXT DEFAULT ''")
        if "chapter" not in qcols: c.execute("ALTER TABLE questions ADD COLUMN chapter TEXT DEFAULT ''")
        if c.execute("SELECT COUNT(*) FROM exams").fetchone()[0] == 0:
            eid = str(uuid.uuid4())
            c.execute("INSERT INTO exams VALUES(?,?,?,?,?,?,?)",(eid,"آزمون نمونه عمران","عمران",0,0,20,1))
            c.execute("INSERT INTO questions VALUES(?,?,?,?,?,?,?)",(str(uuid.uuid4()),eid,"کدام گزینه درباره بار مرده درست‌تر است؟",json.dumps(["بار ناشی از وزن اجزای ثابت","بار زنده","بار برف","بار باد"],ensure_ascii=False),0,"بار مرده ناشی از وزن اجزای ثابت و دائمی ساختمان است.","مبحث ششم؛ بارهای وارد بر ساختمان"))
        if c.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 0:
            c.execute("INSERT INTO notes VALUES(?,?,?,?,?,?,?)",(str(uuid.uuid4()),"جزوه نمونه مقررات ملی","عمران","نمونه نمایشی؛ فایل واقعی باید توسط مدیر بارگذاری شود.", "",0,1))
        qcols = [r["name"] for r in c.execute("PRAGMA table_info(questions)").fetchall()]
        if "topic" not in qcols: c.execute("ALTER TABLE questions ADD COLUMN topic TEXT DEFAULT ''")
        if "chapter" not in qcols: c.execute("ALTER TABLE questions ADD COLUMN chapter TEXT DEFAULT ''")
init()

class Register(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    name: str = Field(default="کاربر سبزیار", max_length=80)
class Login(BaseModel):
    phone: str
class ExamIn(BaseModel):
    title: str
    field: str
    price: int = 0
    is_paid: bool = False
    duration: int = 60
class ComprehensiveTemplateIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    field: str = "همه"
    question_count: int = Field(default=50, ge=5, le=200)
    duration: int = Field(default=90, ge=10, le=240)
    published: bool = True
class QuestionIn(BaseModel):
    body: str
    options: list[str]
    answer: int
    explanation: str = ""
    clause: str = ""
    topic: str = ""
    chapter: str = ""
class NoteIn(BaseModel):
    title: str
    field: str
    description: str = ""
    file_url: str = ""
    price: int = 0
class OrderIn(BaseModel):
    item_type: str
    item_id: str
class SaveAnswers(BaseModel):
    answers: dict
class SubmitIn(BaseModel):
    answers: dict

def token_for(uid, role="user"):
    return jwt.encode({"sub":uid,"role":role,"exp":datetime.now(timezone.utc)+timedelta(days=7)}, SECRET, algorithm=ALGORITHM)
def auth(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"ورود لازم است")
    try: data=jwt.decode(authorization[7:],SECRET,algorithms=[ALGORITHM])
    except JWTError: raise HTTPException(401,"توکن نامعتبر است")
    if data.get("role") != "admin":
        with db() as c:
            row = c.execute("SELECT active FROM users WHERE id=?", (data.get("sub"),)).fetchone()
        if not row:
            raise HTTPException(401, "حساب کاربری معتبر نیست")
        if not row["active"]:
            raise HTTPException(403, "حساب کاربری شما توسط مدیر غیرفعال شده است")
    return data
def admin(user=Depends(auth)):
    if user.get("role") != "admin": raise HTTPException(403,"دسترسی مدیر لازم است")
    return user

@app.get("/admin-panel", response_class=HTMLResponse)
def admin_panel():
    path = os.path.join(os.path.dirname(__file__), "static", "admin.html")
    with open(path, encoding="utf-8") as f: return f.read()

@app.get("/")
def root(): return {"app":"سبزیار","api_version":"0.9.0","status":"running"}

@app.post("/auth/demo-register")
def register(x:Register):
    with db() as c:
        row=c.execute("SELECT id FROM users WHERE phone=?",(x.phone,)).fetchone()
        if row: uid=row["id"]
        else:
            uid=str(uuid.uuid4()); c.execute("INSERT INTO users VALUES(?,?,?,?)",(uid,x.phone,x.name,datetime.utcnow().isoformat()))
    return {"access_token":token_for(uid),"token_type":"bearer","demo":True,"message":"ورود آزمایشی؛ احراز هویت پیامکی هنوز فعال نیست."}

@app.post("/auth/admin-login")
def admin_login(x:Login, password: str):
    if x.phone != ADMIN_USER or password != ADMIN_PASSWORD: raise HTTPException(401,"اطلاعات مدیر نادرست است")
    return {"access_token":token_for("admin","admin"),"token_type":"bearer"}

@app.get("/me")
def me(user=Depends(auth)):
    if user["role"]=="admin": return {"id":"admin","role":"admin"}
    with db() as c:
        r=c.execute("SELECT id,phone,name,created_at FROM users WHERE id=?",(user["sub"],)).fetchone()
        return dict(r) if r else {}

@app.get("/exams")
def exams():
    with db() as c: return [dict(r) for r in c.execute("SELECT id,title,field,price,is_paid,duration FROM exams WHERE published=1")]
@app.get("/notes")
def notes():
    with db() as c: return [dict(r) for r in c.execute("SELECT id,title,field,description,price FROM notes WHERE published=1")]

@app.post("/orders")
def create_order(x:OrderIn,user=Depends(auth)):
    if user["role"]=="admin": raise HTTPException(400,"مدیر خرید انجام نمی‌دهد")
    if x.item_type not in ("exam","note"): raise HTTPException(400,"نوع محصول نامعتبر است")
    table="exams" if x.item_type=="exam" else "notes"
    with db() as c:
        item=c.execute(f"SELECT id,price FROM {table} WHERE id=? AND published=1",(x.item_id,)).fetchone()
        if not item: raise HTTPException(404,"محصول پیدا نشد")
        oid=str(uuid.uuid4())
        c.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?,?)",(oid,user["sub"],x.item_type,x.item_id,item["price"],"pending","",datetime.utcnow().isoformat()))
    # Payment is intentionally not simulated as successful.
    return {"order_id":oid,"amount":item["price"],"status":"pending","payment_url":None,"message":"درگاه پرداخت هنوز متصل نشده؛ این سفارش پرداخت‌شده محسوب نمی‌شود."}

@app.get("/me/orders")
def my_orders(user=Depends(auth)):
    with db() as c: return [dict(r) for r in c.execute("SELECT id,item_type,item_id,amount,status,created_at FROM orders WHERE user_id=? ORDER BY created_at DESC",(user["sub"],))]

@app.post("/exams/{exam_id}/start")
def start_exam(exam_id:str, topic: Optional[str] = None, chapter: Optional[str] = None,
               randomize: bool = False, question_count: Optional[int] = None, user=Depends(auth)):
    with db() as c:
        e=c.execute("SELECT * FROM exams WHERE id=? AND published=1",(exam_id,)).fetchone()
        if not e: raise HTTPException(404,"آزمون پیدا نشد")
        if e["is_paid"] and not c.execute("SELECT 1 FROM entitlements WHERE user_id=? AND item_type='exam' AND item_id=?",(user["sub"],exam_id)).fetchone():
            raise HTTPException(402,"برای شرکت در این آزمون ابتدا باید خرید تکمیل شود.")
        sql="SELECT id,body,options FROM questions WHERE exam_id=?"
        params=[exam_id]
        if topic is not None:
            sql += " AND topic=?"; params.append(topic)
        if chapter is not None:
            sql += " AND chapter=?"; params.append(chapter)
        sql += " ORDER BY RANDOM()" if randomize else " ORDER BY rowid"
        if question_count is not None:
            if question_count < 1 or question_count > 200:
                raise HTTPException(400,"تعداد سؤال باید بین ۱ تا ۲۰۰ باشد")
            sql += " LIMIT ?"; params.append(question_count)
        qs=c.execute(sql,params).fetchall()
        if not qs: raise HTTPException(404,"برای این مبحث یا فصل سؤالی ثبت نشده است")
        aid=str(uuid.uuid4()); now=datetime.utcnow(); deadline=now+timedelta(minutes=e["duration"])
        ids=[q["id"] for q in qs]
        c.execute("INSERT INTO attempts(id,user_id,exam_id,started_at,deadline,question_ids) VALUES(?,?,?,?,?,?)",
                  (aid,user["sub"],exam_id,now.isoformat(),deadline.isoformat(),json.dumps(ids)))
        return {"attempt_id":aid,"deadline":deadline.isoformat(),"exam_title":e["title"],
                "topic":topic,"chapter":chapter,
                "questions":[{"id":q["id"],"body":q["body"],"options":json.loads(q["options"])} for q in qs]}

@app.get("/comprehensive-templates")
def list_comprehensive_templates():
    with db() as c:
        rows=c.execute("SELECT id,title,field,question_count,duration FROM comprehensive_templates WHERE published=1 ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]

@app.get("/admin/comprehensive-templates")
def admin_list_comprehensive_templates(user=Depends(admin)):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM comprehensive_templates ORDER BY created_at DESC").fetchall()]

@app.post("/admin/comprehensive-templates")
def create_comprehensive_template(x: ComprehensiveTemplateIn, user=Depends(admin)):
    tid=str(uuid.uuid4())
    with db() as c:
        c.execute("INSERT INTO comprehensive_templates(id,title,field,question_count,duration,published,created_at) VALUES(?,?,?,?,?,?,?)",
                  (tid,x.title,x.field,x.question_count,x.duration,int(x.published),datetime.utcnow().isoformat()))
    return {"id":tid}

@app.put("/admin/comprehensive-templates/{template_id}")
def update_comprehensive_template(template_id: str, x: ComprehensiveTemplateIn, user=Depends(admin)):
    with db() as c:
        cur=c.execute("UPDATE comprehensive_templates SET title=?,field=?,question_count=?,duration=?,published=? WHERE id=?",
          (x.title,x.field,x.question_count,x.duration,int(x.published),template_id))
        if not cur.rowcount: raise HTTPException(404,"قالب آزمون پیدا نشد")
    return {"updated":True}

@app.delete("/admin/comprehensive-templates/{template_id}")
def delete_comprehensive_template(template_id: str, user=Depends(admin)):
    with db() as c:
        cur=c.execute("DELETE FROM comprehensive_templates WHERE id=?",(template_id,))
        if not cur.rowcount: raise HTTPException(404,"قالب آزمون پیدا نشد")
    return {"deleted":True}

@app.post("/comprehensive-templates/{template_id}/start")
def start_template_exam(template_id: str, user=Depends(auth)):
    with db() as c:
        t=c.execute("SELECT * FROM comprehensive_templates WHERE id=? AND published=1",(template_id,)).fetchone()
        if not t: raise HTTPException(404,"آزمون جامع منتشرشده پیدا نشد")
        sql="SELECT q.id,q.body,q.options FROM questions q JOIN exams e ON e.id=q.exam_id WHERE e.published=1"
        params=[]
        if t["field"] != "همه": sql += " AND e.field=?"; params.append(t["field"])
        sql += " ORDER BY RANDOM() LIMIT ?"; params.append(t["question_count"])
        qs=c.execute(sql,params).fetchall()
        if len(qs)<5: raise HTTPException(404,"برای این آزمون سؤال کافی ثبت نشده است")
        exam_id=str(uuid.uuid4()); aid=str(uuid.uuid4()); now=datetime.utcnow(); deadline=now+timedelta(minutes=t["duration"])
        c.execute("INSERT INTO exams(id,title,field,price,is_paid,duration,published) VALUES(?,?,?,?,?,?,0)",(exam_id,t["title"],t["field"],0,0,t["duration"]))
        ids=[q["id"] for q in qs]
        c.execute("INSERT INTO attempts(id,user_id,exam_id,started_at,deadline,question_ids) VALUES(?,?,?,?,?,?)",(aid,user["sub"],exam_id,now.isoformat(),deadline.isoformat(),json.dumps(ids)))
        return {"attempt_id":aid,"deadline":deadline.isoformat(),"exam_title":t["title"],"field":t["field"],"questions":[{"id":q["id"],"body":q["body"],"options":json.loads(q["options"])} for q in qs]}

@app.post("/exams/comprehensive/start")
def start_comprehensive_exam(field: str = "همه", question_count: int = 50,
                             duration: int = 90, user=Depends(auth)):
    if question_count < 5 or question_count > 200:
        raise HTTPException(400, "تعداد سؤال باید بین ۵ تا ۲۰۰ باشد")
    if duration < 10 or duration > 240:
        raise HTTPException(400, "مدت آزمون باید بین ۱۰ تا ۲۴۰ دقیقه باشد")
    with db() as c:
        sql = """SELECT q.id,q.body,q.options FROM questions q
                 JOIN exams e ON e.id=q.exam_id WHERE e.published=1"""
        params=[]
        if field != "همه":
            sql += " AND e.field=?"
            params.append(field)
        sql += " ORDER BY RANDOM() LIMIT ?"
        params.append(question_count)
        qs=c.execute(sql,params).fetchall()
        if len(qs) < 5:
            raise HTTPException(404, "برای ساخت آزمون جامع سؤال کافی ثبت نشده است")
        session_exam_id=str(uuid.uuid4())
        title="آزمون جامع "+field
        c.execute("INSERT INTO exams(id,title,field,price,is_paid,duration,published) VALUES(?,?,?,?,?,?,0)",
                  (session_exam_id,title,field,0,0,duration))
        aid=str(uuid.uuid4())
        now=datetime.utcnow()
        deadline=now+timedelta(minutes=duration)
        ids=[q["id"] for q in qs]
        c.execute("""INSERT INTO attempts(id,user_id,exam_id,started_at,deadline,question_ids)
                     VALUES(?,?,?,?,?,?)""",
                  (aid,user["sub"],session_exam_id,now.isoformat(),deadline.isoformat(),json.dumps(ids)))
        return {"attempt_id":aid,"deadline":deadline.isoformat(),"exam_title":title,
                "field":field,"questions":[{"id":q["id"],"body":q["body"],
                "options":json.loads(q["options"])} for q in qs]}

@app.put("/attempts/{attempt_id}/answers")
def save_answers(attempt_id:str,x:SaveAnswers,user=Depends(auth)):
    with db() as c:
        a=c.execute("SELECT * FROM attempts WHERE id=? AND user_id=?",(attempt_id,user["sub"])).fetchone()
        if not a: raise HTTPException(404,"آزمون پیدا نشد")
        if a["submitted"]: raise HTTPException(409,"آزمون قبلاً نهایی شده است")
        if datetime.fromisoformat(a["deadline"]) < datetime.utcnow(): raise HTTPException(409,"زمان آزمون پایان یافته است")
        c.execute("UPDATE attempts SET answers=? WHERE id=?",(json.dumps(x.answers),attempt_id))
    return {"saved":True}

@app.post("/attempts/{attempt_id}/submit")
def submit(attempt_id:str,x:SubmitIn,user=Depends(auth)):
    with db() as c:
        a=c.execute("SELECT * FROM attempts WHERE id=? AND user_id=?",(attempt_id,user["sub"])).fetchone()
        if not a: raise HTTPException(404,"آزمون پیدا نشد")
        if a["submitted"]: raise HTTPException(409,"آزمون قبلاً نهایی شده است")
        if datetime.fromisoformat(a["deadline"]) < datetime.utcnow(): x.answers=json.loads(a["answers"] or "{}")
        qids=json.loads(a["question_ids"] or "[]") if "question_ids" in a.keys() else []
        if qids:
            placeholders=",".join("?" for _ in qids)
            qs=c.execute(f"SELECT id,answer,explanation,clause FROM questions WHERE id IN ({placeholders})",qids).fetchall()
        else:
            qs=c.execute("SELECT id,answer,explanation,clause FROM questions WHERE exam_id=?",(a["exam_id"],)).fetchall()
        total=len(qs); correct=sum(1 for q in qs if str(x.answers.get(q["id"],""))==str(q["answer"]))
        score=(100*correct/total) if total else 0
        c.execute("UPDATE attempts SET answers=?,submitted=1,score=? WHERE id=?",(json.dumps(x.answers),score,attempt_id))
        review=[]
        for q in qs:
            review.append({"question_id":q["id"],"selected":x.answers.get(q["id"]),"correct":q["answer"],"is_correct":str(x.answers.get(q["id"],""))==str(q["answer"]),"explanation":q["explanation"],"clause":q["clause"]})
    return {"score":round(score,2),"correct":correct,"total":total,"review":review}

@app.get("/attempts/{attempt_id}/review")
def attempt_review(attempt_id: str, user=Depends(auth)):
    with db() as c:
        a=c.execute("SELECT * FROM attempts WHERE id=? AND user_id=?",(attempt_id,user["sub"])).fetchone()
        if not a: raise HTTPException(404,"کارنامه پیدا نشد")
        if not a["submitted"]: raise HTTPException(409,"کارنامه پس از ثبت نهایی قابل مشاهده است")
        answers=json.loads(a["answers"] or "{}")
        qids=json.loads(a["question_ids"] or "[]") if "question_ids" in a.keys() else []
        if qids:
            placeholders=",".join("?" for _ in qids)
            qs=c.execute(f"SELECT id,body,options,answer,explanation,clause,topic,chapter FROM questions WHERE id IN ({placeholders})",qids).fetchall()
        else:
            qs=c.execute("SELECT id,body,options,answer,explanation,clause,topic,chapter FROM questions WHERE exam_id=?",(a["exam_id"],)).fetchall()
        items=[]
        for q in qs:
            selected=answers.get(q["id"])
            items.append({"question_id":q["id"],"body":q["body"],"options":json.loads(q["options"]),
                "selected":selected,"correct":q["answer"],"is_correct":str(selected)==str(q["answer"]),
                "explanation":q["explanation"],"clause":q["clause"],"topic":q["topic"],"chapter":q["chapter"]})
        return {"attempt_id":attempt_id,"exam_id":a["exam_id"],"score":a["score"],"questions":items}

@app.get("/catalog/fields")
def catalog_fields():
    with db() as c:
        return [r[0] for r in c.execute("SELECT DISTINCT field FROM exams WHERE published=1 ORDER BY field")]

@app.get("/me/attempts")
def history(user=Depends(auth)):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT a.id,a.exam_id,e.title,a.started_at,a.submitted,a.score FROM attempts a JOIN exams e ON e.id=a.exam_id WHERE a.user_id=? ORDER BY a.started_at DESC",(user["sub"],))]



@app.get("/me/performance")
def my_performance(user=Depends(auth)):
    with db() as c:
        rows = c.execute("""
            SELECT score, started_at FROM attempts
            WHERE user_id=? AND submitted=1
            ORDER BY started_at ASC
        """, (user["sub"],)).fetchall()
        scores=[float(r["score"] or 0) for r in rows]
        total=len(scores)
        return {
            "completed": total,
            "average_score": round(sum(scores)/total, 1) if total else 0,
            "best_score": round(max(scores), 1) if total else 0,
            "latest_score": round(scores[-1], 1) if total else 0,
            "improvement": round(scores[-1]-scores[0], 1) if total > 1 else 0,
            "recent_scores": [round(v,1) for v in scores[-10:]]
        }

@app.get("/me/leaderboard")
def my_leaderboard(user=Depends(auth)):
    """رتبه‌بندی ناشناس بر اساس میانگین نمره آزمون‌های نهایی‌شده."""
    with db() as c:
        rows=c.execute("""
            SELECT u.id, COUNT(a.id) completed, AVG(a.score) average_score,
                   MAX(a.score) best_score
            FROM users u JOIN attempts a ON a.user_id=u.id
            WHERE COALESCE(u.active,1)=1 AND a.submitted=1
            GROUP BY u.id HAVING COUNT(a.id)>0
            ORDER BY AVG(a.score) DESC, MAX(a.score) DESC, COUNT(a.id) DESC
            LIMIT 10
        """).fetchall()
        all_rows=c.execute("""
            SELECT u.id, AVG(a.score) average_score, MAX(a.score) best_score,
                   COUNT(a.id) completed
            FROM users u JOIN attempts a ON a.user_id=u.id
            WHERE COALESCE(u.active,1)=1 AND a.submitted=1
            GROUP BY u.id HAVING COUNT(a.id)>0
            ORDER BY AVG(a.score) DESC, MAX(a.score) DESC, COUNT(a.id) DESC
        """).fetchall()
        rank=next((i+1 for i,r in enumerate(all_rows) if r["id"]==user["sub"]),None)
        top=[{"rank":i+1,"label":f"داوطلب {i+1}",
              "average_score":round(float(r["average_score"] or 0),1),
              "best_score":round(float(r["best_score"] or 0),1),
              "completed":r["completed"]} for i,r in enumerate(rows)]
        return {"my_rank":rank,"participants":len(all_rows),"top":top}

@app.get("/catalog/topics")
def catalog_topics(field: Optional[str] = None):
    """فهرست مباحث و فصل‌های دارای سؤال در آزمون‌های منتشرشده."""
    with db() as c:
        sql = """SELECT q.topic, q.chapter, e.field, COUNT(*) AS question_count,
                        COUNT(DISTINCT e.id) AS exam_count
                 FROM questions q JOIN exams e ON e.id=q.exam_id
                 WHERE e.published=1 AND (COALESCE(q.topic,'')<>'' OR COALESCE(q.chapter,'')<>'')"""
        params = []
        if field:
            sql += " AND e.field=?"
            params.append(field)
        sql += " GROUP BY q.topic,q.chapter,e.field ORDER BY e.field,q.topic,q.chapter"
        return [dict(r) for r in c.execute(sql, params).fetchall()]

@app.get("/me/topic-analytics")
def topic_analytics(user=Depends(auth)):
    """تحلیل پاسخ‌های ثبت‌شده در آزمون‌های نهایی‌شده، به تفکیک مبحث."""
    with db() as c:
        rows = c.execute("""
            SELECT q.id AS question_id, q.topic, q.chapter, q.answer, a.answers, a.question_ids
            FROM attempts a JOIN questions q ON q.exam_id=a.exam_id
            WHERE a.user_id=? AND a.submitted=1
        """, (user["sub"],)).fetchall()
        agg = {}
        for r in rows:
            selected_ids=json.loads(r["question_ids"] or "[]") if "question_ids" in r.keys() else []
            if selected_ids and r["question_id"] not in selected_ids:
                continue
            topic = (r["topic"] or "").strip() or "بدون دسته‌بندی"
            chapter = (r["chapter"] or "").strip()
            key = (topic, chapter)
            item = agg.setdefault(key, {"topic":topic,"chapter":chapter,"answered":0,"correct":0,"total_seen":0})
            item["total_seen"] += 1
            answers = json.loads(r["answers"] or "{}")
            if r["question_id"] in answers:
                item["answered"] += 1
                if str(answers[r["question_id"]]) == str(r["answer"]):
                    item["correct"] += 1
        result=[]
        for item in agg.values():
            item["accuracy"] = round(100*item["correct"]/item["answered"], 1) if item["answered"] else 0
            result.append(item)
        result.sort(key=lambda x:(x["accuracy"],x["topic"],x["chapter"]))
        return result

@app.get("/me/bookmarks")
def list_bookmarks(user=Depends(auth)):
    with db() as c:
        rows = c.execute("""
            SELECT b.id AS bookmark_id,b.created_at,q.id AS question_id,q.body,q.options,
                   q.explanation,q.clause,q.topic,q.chapter,e.title AS exam_title,e.field
            FROM question_bookmarks b
            JOIN questions q ON q.id=b.question_id
            JOIN exams e ON e.id=q.exam_id
            WHERE b.user_id=? ORDER BY b.created_at DESC
        """,(user["sub"],)).fetchall()
        result=[]
        for row in rows:
            item=dict(row)
            item["options"]=json.loads(item["options"])
            result.append(item)
        return result

@app.put("/me/bookmarks/{question_id}")
def add_bookmark(question_id:str,user=Depends(auth)):
    with db() as c:
        if not c.execute("SELECT 1 FROM questions q JOIN exams e ON e.id=q.exam_id WHERE q.id=? AND e.published=1",(question_id,)).fetchone():
            raise HTTPException(404,"سؤال پیدا نشد")
        c.execute("INSERT OR IGNORE INTO question_bookmarks(id,user_id,question_id,created_at) VALUES(?,?,?,?)",
                  (str(uuid.uuid4()),user["sub"],question_id,datetime.utcnow().isoformat()))
    return {"saved":True}

@app.delete("/me/bookmarks/{question_id}")
def remove_bookmark(question_id:str,user=Depends(auth)):
    with db() as c:
        c.execute("DELETE FROM question_bookmarks WHERE user_id=? AND question_id=?",(user["sub"],question_id))
    return {"saved":False}

@app.post("/admin/notes/{note_id}/upload")
async def upload_note_pdf(note_id: str, file: UploadFile = File(...), user=Depends(admin)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(415, "فقط فایل PDF پذیرفته می‌شود")
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(415, "نوع فایل معتبر نیست")
    fid = str(uuid.uuid4())
    stored = fid + ".pdf"
    dest = os.path.join(FILES_DIR, stored)
    size = 0
    try:
        with db() as c:
            if not c.execute("SELECT 1 FROM notes WHERE id=?", (note_id,)).fetchone():
                raise HTTPException(404, "جزوه پیدا نشد")
        with open(dest, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk: break
                size += len(chunk)
                if size > MAX_PDF_BYTES:
                    raise HTTPException(413, "حجم فایل بیش از حد مجاز است")
                out.write(chunk)
        with open(dest, "rb") as check:
            if check.read(5) != b"%PDF-":
                raise HTTPException(415, "محتوای فایل PDF معتبر نیست")
        with db() as c:
            c.execute("INSERT INTO note_files VALUES(?,?,?,?,?,?)",
                      (fid, note_id, stored, os.path.basename(file.filename), size, datetime.utcnow().isoformat()))
            c.execute("UPDATE notes SET file_url=? WHERE id=?", (fid, note_id))
        return {"file_id": fid, "size": size, "message": "فایل با موفقیت بارگذاری شد"}
    except Exception:
        if os.path.exists(dest): os.remove(dest)
        raise
    finally:
        await file.close()

@app.get("/notes/{note_id}/download")
def download_note(note_id: str, user=Depends(auth)):
    with db() as c:
        note = c.execute("SELECT * FROM notes WHERE id=? AND published=1", (note_id,)).fetchone()
        if not note: raise HTTPException(404, "جزوه پیدا نشد")
        if note["price"] > 0 and not c.execute(
            "SELECT 1 FROM entitlements WHERE user_id=? AND item_type='note' AND item_id=?",
            (user["sub"], note_id)).fetchone():
            raise HTTPException(402, "برای دریافت این جزوه ابتدا خرید را تکمیل کنید")
        f = c.execute("SELECT * FROM note_files WHERE note_id=? ORDER BY uploaded_at DESC LIMIT 1", (note_id,)).fetchone()
        if not f: raise HTTPException(404, "فایل این جزوه هنوز بارگذاری نشده است")
        path = os.path.join(FILES_DIR, f["stored_name"])
        if not os.path.isfile(path): raise HTTPException(404, "فایل در سرور پیدا نشد")
        return FileResponse(path, media_type="application/pdf", filename=f["original_name"])

@app.put("/admin/notes/{note_id}/publish")
def publish_note(note_id: str, published: bool, user=Depends(admin)):
    with db() as c:
        cur = c.execute("UPDATE notes SET published=? WHERE id=?", (int(published), note_id))
        if cur.rowcount == 0: raise HTTPException(404, "جزوه پیدا نشد")
    return {"published": published}

@app.put("/admin/exams/{exam_id}/publish")
def publish_exam(exam_id: str, published: bool, user=Depends(admin)):
    with db() as c:
        cur = c.execute("UPDATE exams SET published=? WHERE id=?", (int(published), exam_id))
        if cur.rowcount == 0: raise HTTPException(404, "آزمون پیدا نشد")
    return {"published": published}

@app.get("/admin/notes")
def admin_notes(user=Depends(admin)):
    with db() as c: return [dict(r) for r in c.execute("SELECT * FROM notes ORDER BY title")]


@app.get("/admin/exams")
def admin_exam_list(user=Depends(admin)):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM exams ORDER BY title")]

@app.get("/admin/exams/{exam_id}/questions")
def admin_question_list(exam_id:str,user=Depends(admin)):
    with db() as c:
        if not c.execute("SELECT 1 FROM exams WHERE id=?",(exam_id,)).fetchone(): raise HTTPException(404,"آزمون پیدا نشد")
        rows=c.execute("SELECT * FROM questions WHERE exam_id=? ORDER BY rowid",(exam_id,)).fetchall()
        return [{**dict(r),"options":json.loads(r["options"])} for r in rows]

@app.put("/admin/questions/{question_id}")
def edit_question(question_id:str,x:QuestionIn,user=Depends(admin)):
    if len(x.options)<2 or not 0<=x.answer<len(x.options): raise HTTPException(400,"گزینه یا پاسخ صحیح نامعتبر است")
    with db() as c:
        cur=c.execute("UPDATE questions SET body=?,options=?,answer=?,explanation=?,clause=?,topic=?,chapter=? WHERE id=?",
          (x.body,json.dumps(x.options,ensure_ascii=False),x.answer,x.explanation,x.clause,x.topic,x.chapter,question_id))
        if cur.rowcount==0: raise HTTPException(404,"سؤال پیدا نشد")
    return {"updated":True}

@app.delete("/admin/questions/{question_id}")
def remove_question(question_id:str,user=Depends(admin)):
    with db() as c:
        q=c.execute("SELECT exam_id FROM questions WHERE id=?",(question_id,)).fetchone()
        if not q: raise HTTPException(404,"سؤال پیدا نشد")
        if c.execute("SELECT 1 FROM attempts WHERE exam_id=? LIMIT 1",(q["exam_id"],)).fetchone():
            raise HTTPException(409,"این آزمون سابقه شرکت دارد؛ برای حفظ کارنامه‌ها حذف سؤال مجاز نیست.")
        c.execute("DELETE FROM questions WHERE id=?",(question_id,))
    return {"deleted":True}

@app.put("/admin/exams/{exam_id}")
def edit_exam(exam_id:str,x:ExamIn,user=Depends(admin)):
    with db() as c:
        cur=c.execute("UPDATE exams SET title=?,field=?,price=?,is_paid=?,duration=? WHERE id=?",
          (x.title,x.field,x.price,int(x.is_paid),x.duration,exam_id))
        if cur.rowcount==0: raise HTTPException(404,"آزمون پیدا نشد")
    return {"updated":True}

@app.delete("/admin/exams/{exam_id}")
def remove_exam(exam_id:str,user=Depends(admin)):
    with db() as c:
        if c.execute("SELECT 1 FROM attempts WHERE exam_id=? LIMIT 1",(exam_id,)).fetchone():
            raise HTTPException(409,"این آزمون سابقه شرکت‌کننده دارد؛ به‌جای حذف، انتشار آن را غیرفعال کنید.")
        c.execute("DELETE FROM questions WHERE exam_id=?",(exam_id,))
        cur=c.execute("DELETE FROM exams WHERE id=?",(exam_id,))
        if cur.rowcount==0: raise HTTPException(404,"آزمون پیدا نشد")
    return {"deleted":True}

@app.put("/admin/notes/{note_id}")
def edit_note(note_id:str,x:NoteIn,user=Depends(admin)):
    with db() as c:
        cur=c.execute("UPDATE notes SET title=?,field=?,description=?,price=? WHERE id=?",
          (x.title,x.field,x.description,x.price,note_id))
        if cur.rowcount==0: raise HTTPException(404,"جزوه پیدا نشد")
    return {"updated":True}

@app.delete("/admin/notes/{note_id}")
def remove_note(note_id:str,user=Depends(admin)):
    with db() as c:
        if c.execute("SELECT 1 FROM entitlements WHERE item_type='note' AND item_id=? LIMIT 1",(note_id,)).fetchone():
            raise HTTPException(409,"این جزوه خریداری شده است؛ انتشار آن را غیرفعال کنید.")
        files=c.execute("SELECT stored_name FROM note_files WHERE note_id=?",(note_id,)).fetchall()
        c.execute("DELETE FROM note_files WHERE note_id=?",(note_id,))
        cur=c.execute("DELETE FROM notes WHERE id=?",(note_id,))
        if cur.rowcount==0: raise HTTPException(404,"جزوه پیدا نشد")
        for f in files:
            fp=os.path.join(FILES_DIR,f["stored_name"])
            if os.path.isfile(fp): os.remove(fp)
    return {"deleted":True}

@app.get("/admin/performance")
def admin_performance(user=Depends(admin)):
    with db() as c:
        rows=c.execute("""SELECT e.id exam_id,e.title,
          COUNT(a.id) attempts,ROUND(AVG(a.score),1) average_score,
          SUM(CASE WHEN a.submitted=1 THEN 1 ELSE 0 END) completed
          FROM exams e LEFT JOIN attempts a ON a.exam_id=e.id
          GROUP BY e.id,e.title ORDER BY attempts DESC""").fetchall()
        return [dict(r) for r in rows]

@app.get("/admin/question-taxonomy")
def question_taxonomy(user=Depends(admin)):
    with db() as c:
        topics=c.execute("SELECT DISTINCT topic FROM questions WHERE topic IS NOT NULL AND topic<>'' ORDER BY topic").fetchall()
        chapters=c.execute("SELECT DISTINCT chapter FROM questions WHERE chapter IS NOT NULL AND chapter<>'' ORDER BY chapter").fetchall()
        return {"topics":[r[0] for r in topics],"chapters":[r[0] for r in chapters]}

@app.get("/admin/users")
def admin_users(user=Depends(admin)):
    with db() as c:
        return [dict(r) for r in c.execute("""SELECT u.id,u.phone,u.name,u.created_at,
          COALESCE(u.active,1) active,COUNT(a.id) attempts,ROUND(AVG(a.score),1) average_score
          FROM users u LEFT JOIN attempts a ON a.user_id=u.id
          GROUP BY u.id ORDER BY u.created_at DESC LIMIT 300""")]

@app.put("/admin/users/{user_id}/status")
def set_user_status(user_id: str, active: bool, user=Depends(admin)):
    with db() as c:
        cur = c.execute("UPDATE users SET active=? WHERE id=?", (int(active), user_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "کاربر پیدا نشد")
    return {"updated": True, "active": active}

# Admin management endpoints
@app.post("/admin/exams")
def add_exam(x:ExamIn,user=Depends(admin)):
    eid=str(uuid.uuid4())
    with db() as c: c.execute("INSERT INTO exams VALUES(?,?,?,?,?,?,1)",(eid,x.title,x.field,x.price,int(x.is_paid),x.duration))
    return {"id":eid}
@app.post("/admin/exams/{exam_id}/questions")
def add_question(exam_id:str,x:QuestionIn,user=Depends(admin)):
    if len(x.options)<2 or not 0<=x.answer<len(x.options): raise HTTPException(400,"گزینه یا پاسخ صحیح نامعتبر است")
    qid=str(uuid.uuid4())
    with db() as c:
        if not c.execute("SELECT 1 FROM exams WHERE id=?",(exam_id,)).fetchone(): raise HTTPException(404,"آزمون پیدا نشد")
        c.execute("INSERT INTO questions(id,exam_id,body,options,answer,explanation,clause,topic,chapter) VALUES(?,?,?,?,?,?,?,?,?)",
          (qid,exam_id,x.body,json.dumps(x.options,ensure_ascii=False),x.answer,x.explanation,x.clause,x.topic,x.chapter))
    return {"id":qid}

@app.post("/admin/exams/{exam_id}/questions/import-csv")
async def import_questions_csv(exam_id: str, file: UploadFile = File(...), user=Depends(admin)):
    """CSV columns: body, option1..option4, answer (zero-based), explanation, clause, topic, chapter."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(415, "فقط فایل CSV پذیرفته می‌شود")
    raw = await file.read(5 * 1024 * 1024 + 1)
    await file.close()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(413, "حجم فایل بیش از ۵ مگابایت است")
    try:
        content = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(content))
        required = {"body", "option1", "option2", "answer"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise HTTPException(400, "ستون‌های لازم: body, option1, option2, answer")
        rows = list(reader)
    except UnicodeDecodeError:
        raise HTTPException(400, "فایل باید با UTF-8 ذخیره شده باشد")
    if not rows:
        raise HTTPException(400, "فایل خالی است")
    if len(rows) > 1000:
        raise HTTPException(413, "در هر بار حداکثر ۱۰۰۰ سؤال قابل ورود است")
    with db() as c:
        if not c.execute("SELECT 1 FROM exams WHERE id=?", (exam_id,)).fetchone():
            raise HTTPException(404, "آزمون پیدا نشد")
        added = 0
        for line_no, row in enumerate(rows, start=2):
            body = (row.get("body") or "").strip()
            options = [(row.get(f"option{i}") or "").strip() for i in range(1, 5)]
            options = [v for v in options if v]
            try:
                answer = int((row.get("answer") or "").strip())
            except ValueError:
                raise HTTPException(400, f"شماره پاسخ در سطر {line_no} معتبر نیست؛ از صفر شروع کنید")
            if not body or len(options) < 2 or not 0 <= answer < len(options):
                raise HTTPException(400, f"متن، گزینه‌ها یا پاسخ صحیح در سطر {line_no} نامعتبر است")
            c.execute("""INSERT INTO questions(id,exam_id,body,options,answer,explanation,clause,topic,chapter)
                         VALUES(?,?,?,?,?,?,?,?,?)""",
                      (str(uuid.uuid4()), exam_id, body, json.dumps(options, ensure_ascii=False), answer,
                       (row.get("explanation") or "").strip(), (row.get("clause") or "").strip(),
                       (row.get("topic") or "").strip(), (row.get("chapter") or "").strip()))
            added += 1
    return {"imported": added}

@app.post("/admin/notes")
def add_note(x:NoteIn,user=Depends(admin)):
    nid=str(uuid.uuid4())
    with db() as c: c.execute("INSERT INTO notes VALUES(?,?,?,?,?,?,1)",(nid,x.title,x.field,x.description,x.file_url,x.price))
    return {"id":nid}
@app.get("/admin/analytics")
def analytics(user=Depends(admin)):
    with db() as c:
        return {
            "users":c.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "exams":c.execute("SELECT COUNT(*) FROM exams").fetchone()[0],
            "notes":c.execute("SELECT COUNT(*) FROM notes").fetchone()[0],
            "attempts":c.execute("SELECT COUNT(*) FROM attempts").fetchone()[0],
            "orders_pending":c.execute("SELECT COUNT(*) FROM orders WHERE status='pending'").fetchone()[0],
            "revenue_confirmed":c.execute("SELECT COALESCE(SUM(amount),0) FROM orders WHERE status='paid'").fetchone()[0]
        }
@app.get("/admin/orders")
def admin_orders(user=Depends(admin)):
    with db() as c: return [dict(r) for r in c.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 200")]

@app.post("/admin/orders/{order_id}/confirm")
def confirm_order(order_id:str,user=Depends(admin)):
    # Manual confirmation is for controlled testing only; production must verify gateway callback.
    with db() as c:
        o=c.execute("SELECT * FROM orders WHERE id=?",(order_id,)).fetchone()
        if not o: raise HTTPException(404,"سفارش پیدا نشد")
        c.execute("UPDATE orders SET status='paid',gateway_ref='manual-test' WHERE id=?",(order_id,))
        c.execute("INSERT INTO entitlements VALUES(?,?,?,?,?)",(str(uuid.uuid4()),o["user_id"],o["item_type"],o["item_id"],order_id))
    return {"confirmed":True,"warning":"تأیید دستی فقط برای تست؛ در نسخه عملیاتی باید callback معتبر درگاه بررسی شود."}
