import os, json, secrets, base64, re
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, session, redirect, url_for, render_template, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
import requests

app=Flask(__name__)
app.secret_key=os.environ.get("SECRET_KEY","CHANGE_THIS_SECRET_KEY")
app.config.update(
    SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL","sqlite:///mhbnhost.db").replace("postgres://","postgresql+psycopg://").replace("postgresql://","postgresql+psycopg://"),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    MAX_CONTENT_LENGTH=12*1024*1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE","true").lower()=="true"
)
db=SQLAlchemy(app)
AGENT_TOKEN=os.environ.get("AGENT_TOKEN","")
OWNER_PASSWORD=os.environ.get("OWNER_PASSWORD","")
PAPER_UA="MHBN-HOST/3.0 (Paper server manager)"

class User(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    username=db.Column(db.String(40),unique=True,nullable=False)
    password_hash=db.Column(db.String(255),nullable=False)
    created_at=db.Column(db.DateTime,default=datetime.utcnow)

class Server(db.Model):
    id=db.Column(db.String(16),primary_key=True)
    name=db.Column(db.String(48),nullable=False)
    owner_id=db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False)
    version=db.Column(db.String(20),default="1.21.11")
    gamemode=db.Column(db.String(20),default="survival")
    difficulty=db.Column(db.String(20),default="normal")
    max_players=db.Column(db.Integer,default=20)
    online_mode=db.Column(db.Boolean,default=True)
    ram=db.Column(db.Float,default=3.5)
    port=db.Column(db.Integer,default=25565)
    status=db.Column(db.String(30),default="queued")
    created_at=db.Column(db.DateTime,default=datetime.utcnow)
    owner=db.relationship("User",backref="servers")

class Job(db.Model):
    id=db.Column(db.Integer,primary_key=True)
    server_id=db.Column(db.String(16),nullable=False)
    action=db.Column(db.String(24),nullable=False)
    payload=db.Column(db.Text,default="{}")
    state=db.Column(db.String(16),default="pending")
    claimed_at=db.Column(db.DateTime)
    created_at=db.Column(db.DateTime,default=datetime.utcnow)

class ServerInfo(db.Model):
    server_id=db.Column(db.String(16),db.ForeignKey("server.id"),primary_key=True)
    running=db.Column(db.Boolean,default=False)
    logs=db.Column(db.Text,default="")
    host_ip=db.Column(db.String(255),default="")
    updated_at=db.Column(db.DateTime,default=datetime.utcnow)

def me():
    return db.session.get(User,session.get("uid")) if session.get("uid") else None
def owner_mode():
    return bool(session.get("owner_authenticated"))
def login_required(fn):
    @wraps(fn)
    def wrapper(*args,**kwargs):
        if not me(): return redirect(url_for("login"))
        return fn(*args,**kwargs)
    return wrapper
def owner_required(fn):
    @wraps(fn)
    def wrapper(*args,**kwargs):
        if not owner_mode(): return redirect(url_for("owner_login"))
        return fn(*args,**kwargs)
    return wrapper
def can_manage(server):
    u=me()
    return bool(owner_mode() or (u and server.owner_id==u.id))
def enqueue(server,action,payload=None):
    data=dict(payload or {})
    data.setdefault("ram",server.ram)
    data.setdefault("port",server.port)
    db.session.add(Job(server_id=server.id,action=action,payload=json.dumps(data),state="pending"))
    if action in ("create","start","restart"): server.status="queued"
    db.session.commit()
def agent_auth():
    if not AGENT_TOKEN: return False,503
    good=secrets.compare_digest(request.headers.get("X-MHBN-Agent",""),AGENT_TOKEN)
    return good, (200 if good else 401)

@app.context_processor
def inject_context():
    return {"me":me(),"owner_mode":owner_mode()}

@app.route("/")
def index():
    if me(): return redirect(url_for("user_panel"))
    if owner_mode(): return redirect(url_for("owner_panel"))
    return redirect(url_for("login"))

@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        username=request.form.get("username","").strip()
        password=request.form.get("password","")
        if len(username)<3 or len(username)>40 or not re.fullmatch(r"[A-Za-z0-9_.-]+",username):
            flash("Tên đăng nhập 3–40 ký tự, chỉ dùng chữ, số, dấu chấm, gạch ngang hoặc gạch dưới.")
        elif len(password)<8:
            flash("Mật khẩu phải có ít nhất 8 ký tự.")
        elif User.query.filter_by(username=username).first():
            flash("Tên đăng nhập đã tồn tại.")
        else:
            user=User(username=username,password_hash=generate_password_hash(password))
            db.session.add(user);db.session.commit()
            session.clear();session["uid"]=user.id
            return redirect(url_for("user_panel"))
    return render_template("auth.html",mode="register")

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        user=User.query.filter_by(username=request.form.get("username","").strip()).first()
        if user and check_password_hash(user.password_hash,request.form.get("password","")):
            session.clear();session["uid"]=user.id
            return redirect(url_for("user_panel"))
        flash("Sai tên đăng nhập hoặc mật khẩu.")
    return render_template("auth.html",mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/owner/login",methods=["GET","POST"])
def owner_login():
    if request.method=="POST":
        supplied=request.form.get("password","")
        if OWNER_PASSWORD and secrets.compare_digest(supplied,OWNER_PASSWORD):
            session.clear();session["owner_authenticated"]=True
            return redirect(url_for("owner_panel"))
        flash("Mật khẩu Owner không đúng hoặc chưa được cấu hình trên Render.")
    return render_template("owner_login.html")

@app.route("/owner/logout")
@owner_required
def owner_logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/user")
@login_required
def user_panel():
    servers=Server.query.filter_by(owner_id=me().id).order_by(Server.created_at.desc()).all()
    return render_template("user.html",servers=servers)

@app.route("/owner")
@owner_required
def owner_panel():
    servers=Server.query.order_by(Server.created_at.desc()).all()
    users=User.query.order_by(User.created_at.desc()).all()
    return render_template("owner.html",servers=servers,users=users)

@app.route("/create",methods=["POST"])
@login_required
def create_server():
    name=request.form.get("name","").strip()
    version=request.form.get("version","1.21.11").strip()
    gm=request.form.get("gamemode","survival")
    difficulty=request.form.get("difficulty","normal")
    try: max_players=max(1,min(100,int(request.form.get("max_players","20"))))
    except ValueError: max_players=20
    if not name or len(name)>48:
        flash("Tên server phải từ 1 đến 48 ký tự.");return redirect(url_for("user_panel"))
    if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?",version):
        flash("Phiên bản Paper không hợp lệ.");return redirect(url_for("user_panel"))
    if gm not in ("survival","creative","adventure","spectator") or difficulty not in ("peaceful","easy","normal","hard"):
        flash("Cấu hình server không hợp lệ.");return redirect(url_for("user_panel"))
    if request.form.get("eula")!="yes":
        flash("Bạn phải xác nhận đã đọc và đồng ý Minecraft EULA.");return redirect(url_for("user_panel"))
    sid=secrets.token_hex(6)
    last_port=db.session.query(db.func.max(Server.port)).scalar()
    port=max(25565,(last_port or 25564)+1)
    if port>65535:
        flash("Đã hết dải port được cấp.");return redirect(url_for("user_panel"))
    s=Server(id=sid,name=name,owner_id=me().id,version=version,gamemode=gm,difficulty=difficulty,
      max_players=max_players,online_mode=request.form.get("online_mode")=="on",ram=3.5,port=port,status="queued")
    db.session.add(s);db.session.flush()
    payload={"name":name,"version":version,"ram":3.5,"port":port,"gamemode":gm,
      "difficulty":difficulty,"max_players":max_players,"online_mode":s.online_mode,"eula_accepted":True}
    db.session.add(Job(server_id=sid,action="create",payload=json.dumps(payload),state="pending"))
    db.session.commit()
    flash("Đã gửi yêu cầu! Server đã xuất hiện trong Owner Panel và Agent sẽ tải Paper, tạo thư mục riêng.")
    return redirect(url_for("user_panel"))

@app.route("/server/<sid>")
@login_required
def server_detail(sid):
    s=Server.query.get_or_404(sid)
    if not can_manage(s): return "Forbidden",403
    info=ServerInfo.query.get(sid)
    return render_template("server.html",s=s,info=info)

@app.route("/server/<sid>/action",methods=["POST"])
@login_required
def server_action(sid):
    s=Server.query.get_or_404(sid)
    if not can_manage(s): return "Forbidden",403
    action=request.form.get("action")
    if action not in ("start","stop","restart"): return "Bad action",400
    enqueue(s,action)
    flash("Đã gửi lệnh "+action+".")
    return redirect(url_for("server_detail",sid=sid))

@app.route("/server/<sid>/command",methods=["POST"])
@login_required
def server_command(sid):
    s=Server.query.get_or_404(sid)
    if not can_manage(s): return "Forbidden",403
    command=request.form.get("command","").strip()
    if not command or len(command)>500:
        flash("Lệnh không hợp lệ.")
    else:
        enqueue(s,"command",{"command":command})
        flash("Đã gửi lệnh console.")
    return redirect(url_for("server_detail",sid=sid))

@app.route("/server/<sid>/plugin",methods=["POST"])
@login_required
def upload_plugin(sid):
    s=Server.query.get_or_404(sid)
    if not can_manage(s): return "Forbidden",403
    f=request.files.get("plugin")
    if not f or not f.filename or not f.filename.lower().endswith(".jar"):
        flash("Chỉ chấp nhận plugin định dạng .jar.")
    else:
        data=f.read()
        if len(data)>8*1024*1024:
            flash("Plugin tối đa 8 MB trong bản này.")
        elif not data:
            flash("File plugin trống.")
        else:
            payload={"filename":os.path.basename(f.filename),"content_b64":base64.b64encode(data).decode("ascii")}
            enqueue(s,"plugin_upload",payload)
            flash("Đã gửi plugin đến Agent. Restart server để nạp plugin.")
    return redirect(url_for("server_detail",sid=sid))

@app.route("/owner/server/<sid>/ram",methods=["POST"])
@owner_required
def owner_set_ram(sid):
    s=Server.query.get_or_404(sid)
    try: ram=float(request.form.get("ram","3.5"))
    except ValueError: ram=0
    if ram<1 or ram>16:
        flash("RAM phải từ 1 đến 16 GB.")
    else:
        s.ram=ram
        enqueue(s,"set_ram",{"ram":ram})
        flash("RAM đã cập nhật; áp dụng ở lần Start tiếp theo.")
    return redirect(url_for("owner_panel"))

@app.route("/owner/server/<sid>/delete",methods=["POST"])
@owner_required
def owner_delete_server(sid):
    s=Server.query.get_or_404(sid)
    enqueue(s,"delete")
    s.status="deleting";db.session.commit()
    flash("Đã gửi yêu cầu xóa thư mục server.")
    return redirect(url_for("owner_panel"))

@app.route("/api/paper/versions")
def paper_versions():
    try:
        r=requests.get("https://fill.papermc.io/v3/projects/paper",headers={"User-Agent":PAPER_UA},timeout=20)
        r.raise_for_status()
        data=r.json()
        versions=data.get("versions",{})
        vals=[]
        for group in versions.values():
            if isinstance(group,list): vals.extend(str(x) for x in group)
        vals=list(dict.fromkeys(vals))
        vals.sort(key=lambda x:tuple(int(p) for p in x.split(".")),reverse=True)
        return jsonify(versions=vals[:80])
    except Exception:
        return jsonify(versions=["1.21.11","1.21.10","1.21.8","1.21.5"],fallback=True)

@app.route("/api/agent/jobs",methods=["GET"])
def agent_jobs():
    ok,code=agent_auth()
    if not ok: return jsonify(error="Agent token missing or invalid"),code
    now=datetime.utcnow()
    stale=now-timedelta(minutes=3)
    jobs=Job.query.filter((Job.state=="pending")|((Job.state=="claimed")&(Job.claimed_at<stale))).order_by(Job.id).limit(8).all()
    result=[]
    for j in jobs:
        j.state="claimed";j.claimed_at=now
        result.append({"id":j.id,"server_id":j.server_id,"action":j.action,"payload":json.loads(j.payload or "{}")})
    db.session.commit()
    return jsonify(jobs=result)

@app.route("/api/agent/complete",methods=["POST"])
def agent_complete():
    ok,code=agent_auth()
    if not ok:return jsonify(error="Agent token missing or invalid"),code
    d=request.get_json(force=True)
    j=db.session.get(Job,int(d.get("job_id",0)))
    if j:
        j.state="done" if d.get("ok") else "failed"
        j.claimed_at=None
    s=Server.query.get(d.get("server_id"))
    if s and d.get("status"):s.status=d["status"]
    db.session.commit()
    return jsonify(ok=True)

@app.route("/api/agent/report",methods=["POST"])
def agent_report():
    ok,code=agent_auth()
    if not ok:return jsonify(error="Agent token missing or invalid"),code
    d=request.get_json(force=True)
    s=Server.query.get(d.get("server_id"))
    if not s:return jsonify(error="unknown server"),404
    if d.get("status"):s.status=d["status"]
    info=ServerInfo.query.get(s.id) or ServerInfo(server_id=s.id)
    info.running=bool(d.get("running",False))
    info.logs=str(d.get("logs",info.logs))[-16000:]
    info.host_ip=str(d.get("host_ip",info.host_ip))[:255]
    info.updated_at=datetime.utcnow()
    db.session.add(info);db.session.commit()
    return jsonify(ok=True)

@app.route("/health")
def health():
    return jsonify(ok=True,app="MHBN HOST 3.0",agent_endpoint="/api/agent/jobs")

@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify(error="API route not found",path=request.path,app="MHBN HOST 3.0"),404
    return "Không tìm thấy trang.",404

with app.app_context():
    db.create_all()

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
