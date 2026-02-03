from flask import Flask, request, jsonify, render_template, redirect, flash, send_from_directory
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3, os, uuid, random
from PIL import Image

app = Flask(__name__)
app.secret_key = "secret"

UPLOAD_FOLDER = "uploads"
THUMB_FOLDER = "static/uploads"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["THUMB_FOLDER"] = THUMB_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024   # 1GB uploads

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(THUMB_FOLDER, exist_ok=True)

login_manager = LoginManager(app)
login_manager.login_view = "login"

# ---------------- DB ----------------

def db():
    return sqlite3.connect("app.db")

def init_db():
    con=db()
    cur=con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY,
        username TEXT,
        password TEXT)""")

    cur.execute("""CREATE TABLE IF NOT EXISTS files(
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        filename TEXT,
        uid TEXT,
        type TEXT)""")
    con.commit()
    con.close()

# ---------------- USER ----------------

class User(UserMixin):
    def __init__(self,id,username):
        self.id=id
        self.username=username

@login_manager.user_loader
def load_user(id):
    con=db()
    cur=con.cursor()
    cur.execute("SELECT id,username FROM users WHERE id=?", (id,))
    r=cur.fetchone()
    con.close()
    return User(r[0],r[1]) if r else None

# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=request.form["username"]
        p=request.form["password"]

        con=db()
        cur=con.cursor()
        cur.execute("SELECT id,password FROM users WHERE username=?", (u,))
        r=cur.fetchone()
        con.close()

        if r and check_password_hash(r[1],p):
            login_user(User(r[0],u))
            return redirect("/")
        flash("Wrong login")

    return render_template("login.html")

@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method=="POST":
        u=request.form["username"]
        p=generate_password_hash(request.form["password"])

        con=db()
        cur=con.cursor()
        try:
            cur.execute("INSERT INTO users(username,password) VALUES(?,?)",(u,p))
            con.commit()
            return redirect("/login")
        except:
            flash("User exists")
        con.close()

    return render_template("signup.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect("/login")

# ---------------- DASHBOARD ----------------

@app.route("/")
@login_required
def dashboard():
    con=db()
    cur=con.cursor()
    cur.execute("SELECT filename,uid,type FROM files WHERE user_id=?", (current_user.id,))
    files=cur.fetchall()
    con.close()
    return render_template("dashboard.html", files=files)

# ---------------- UPLOAD ----------------

@app.route("/upload", methods=["POST"])
@login_required
def upload():
    f=request.files.get("file")
    if not f:
        return jsonify({"error":"No file"})

    ext=f.filename.rsplit(".",1)[1].lower()
    uid=str(uuid.uuid4())
    filename=secure_filename(f.filename)

    save_name=f"{uid}_{filename}"
    path=os.path.join(UPLOAD_FOLDER,save_name)
    f.save(path)

    filetype="video" if ext in ["mp4","mov","avi","mkv"] else "image"

    if filetype=="image":
        img=Image.open(path)
        img.thumbnail((300,300))
        img.save(os.path.join(THUMB_FOLDER,"thumb_"+save_name))

    con=db()
    cur=con.cursor()
    cur.execute("INSERT INTO files(user_id,filename,uid,type) VALUES(?,?,?,?)",
                (current_user.id,filename,uid,filetype))
    con.commit()
    con.close()

    return jsonify({"link": request.host_url + "share/" + uid})

# ---------------- SHARE PUBLIC ----------------

@app.route("/share/<uid>")
def share(uid):
    con=db()
    cur=con.cursor()
    cur.execute("SELECT filename,type FROM files WHERE uid=?", (uid,))
    r=cur.fetchone()
    con.close()

    if not r:
        return "Not found"

    return send_from_directory(UPLOAD_FOLDER, f"{uid}_{r[0]}")

# ---------------- RUN ----------------

if __name__=="__main__":
    init_db()
    app.run(debug=True)
