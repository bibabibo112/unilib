import os
import sys
import requests
from datetime import datetime
from functools import wraps
from flask import Flask, jsonify, request, send_from_directory, make_response, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_
from werkzeug.security import generate_password_hash, check_password_hash

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

try:
    from faq_service import find_best_answer, ask_gemini
    print("✅ Đã import chatbot & Gemini từ faq_service.py thành công!")
except ImportError as e:
    print(f"⚠️ Lỗi import faq_service.py: {e}")
    print("⚠️ Sử dụng chatbot đơn giản thay thế")

    def find_best_answer(message, threshold=0.0):
        faq_data = {
            "mượn sách": "Tìm sách và bấm nút Mượn sách.",
            "trả sách": "Vào mục Đã mượn, bấm nút Trả.",
            "thời gian mượn": "14 ngày.",
        }
        message = message.lower()
        for q, a in faq_data.items():
            if q in message:
                return a, 1.0
        return "Xin lỗi, tôi chưa hiểu câu hỏi.", 0.0

    def ask_gemini(message, books_context=""):
        ans, score = find_best_answer(message)
        return ans, score, "fallback"

# ===================== FLASK SETUP =====================
app = Flask(__name__)

app.secret_key = "super_secret_key"
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False

# ===================== CORS HEADERS (FIX DEF-13) =====================
# Bỏ CORS(app, supports_credentials=True) toàn cục, chỉ cho phép Origin tin cậy
ALLOWED_ORIGINS = {"http://localhost:3000", "http://127.0.0.1:3000"}

@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response

@app.route("/<path:path>", methods=["OPTIONS"])
@app.route("/", methods=["OPTIONS"])
def options_handler(path=None):
    return "", 200

# ===================== HELPER VALIDATION (FIX DEF-10) =====================
def get_json_dict():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None

def bad_request(msg="Dữ liệu không hợp lệ"):
    return jsonify({"status": "error", "message": msg}), 400

# ===================== DATABASE SETUP =====================
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

DB_PATH = os.path.join(INSTANCE_DIR, "data.db")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ===================== MODEL =====================
class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255))
    author = db.Column(db.String(255))
    description = db.Column(db.Text)
    isbn = db.Column(db.String(100))
    image = db.Column(db.String(500))
    available = db.Column(db.Boolean, default=True)
    file_path = db.Column(db.String(500))

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class BorrowRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey("book.id"), nullable=False)
    borrow_date = db.Column(db.DateTime, nullable=False)
    return_date = db.Column(db.DateTime, nullable=True)
    returned = db.Column(db.Boolean, default=False)

    user = db.relationship("User", backref="borrow_records")
    book = db.relationship("Book", backref="borrow_records")

# ===================== INIT DATABASE =====================
with app.app_context():
    db.create_all()
    print(f"📘 Database initialized at: {DB_PATH}")

# ===================== AUTH API =====================
@app.route("/register", methods=["POST"])
def register():
    data = get_json_dict()
    if data is None:                                         # FIX DEF-10
        return bad_request("Dữ liệu JSON không hợp lệ!")

    username = data.get("username")
    password = data.get("password")

    # FIX DEF-10 & DEF-12: kiểm tra kiểu chuỗi và chặn username toàn khoảng trắng
    if (
        not isinstance(username, str)
        or not isinstance(password, str)
        or not username.strip()
        or not password
    ):
        return jsonify({"message": "Thiếu tên đăng nhập hoặc mật khẩu!"}), 400

    username = username.strip()
    if User.query.filter_by(username=username).first():
        return jsonify({"message": "Tên người dùng đã tồn tại!"}), 400

    new_user = User(username=username)
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()

    return jsonify({"message": "Đăng ký thành công!"}), 201

@app.route("/login", methods=["POST"])
def login():
    data = get_json_dict()
    if data is None:                                         # FIX DEF-10
        return bad_request("Dữ liệu JSON không hợp lệ!")

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        return jsonify({"status": "error", "message": "Thiếu tên đăng nhập hoặc mật khẩu!"}), 400

    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({"status": "error", "message": "Tài khoản không tồn tại!"}), 401

    if user.check_password(password):
        session["user_id"] = user.id
        session["username"] = username
        return jsonify({
            "status": "success",
            "message": "Đăng nhập thành công!",
            "user_id": user.id,
            "username": username
        }), 200
    else:
        return jsonify({"status": "error", "message": "Sai mật khẩu!"}), 401

@app.route("/logout", methods=["POST"])
def logout():
    session.pop("user_id", None)
    session.pop("username", None)
    return jsonify({"status": "success", "message": "Đã đăng xuất"})

@app.route("/check-auth", methods=["GET"])
def check_auth():
    if "user_id" in session:
        return jsonify({
            "status": "success",
            "user_id": session["user_id"],
            "username": session.get("username", "")
        })
    return jsonify({"status": "error"}), 401

# ===================== BOOKS API =====================
@app.route("/borrow", methods=["POST"])
def borrow_book():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Chưa đăng nhập"}), 401

    user_id = session["user_id"]
    data = get_json_dict()
    if data is None:                                         # FIX DEF-10
        return bad_request("Dữ liệu không hợp lệ")

    book_id = data.get("book_id")
    if book_id:
        book = db.session.get(Book, book_id)
        if not book:
            return jsonify({"status": "error", "message": "Sách không khả dụng"}), 400
    else:
        title, author = data.get("title"), data.get("author")
        image, isbn = data.get("image"), data.get("isbn")
        if not title or not author:
            return jsonify({"status": "error", "message": "Thiếu thông tin sách"}), 400

        book = Book.query.filter_by(isbn=isbn).first() if isbn else None
        if not book:
            book = Book.query.filter_by(title=title, author=author).first()
        if not book:
            book = Book(title=title, author=author, image=image, isbn=isbn, available=True)
            db.session.add(book)
            db.session.flush()                               # lấy book.id, chưa commit

    # FIX DEF-01: kiểm tra mượn trùng TRƯỚC khi kiểm tra cờ available
    existing = BorrowRecord.query.filter_by(user_id=user_id, book_id=book.id, returned=False).first()
    if existing:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Bạn đã mượn sách này rồi!"}), 400

    if not book.available:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Sách đang được mượn"}), 400

    # FIX DEF-02: giới hạn tối đa 3 cuốn đang mượn (BR-03)
    active_borrows = BorrowRecord.query.filter_by(user_id=user_id, returned=False).count()
    if active_borrows >= 3:
        db.session.rollback()
        return jsonify({
            "status": "error",
            "message": "Bạn đã đạt giới hạn số sách mượn tối đa (3 cuốn)"
        }), 400

    borrow = BorrowRecord(user_id=user_id, book_id=book.id, borrow_date=datetime.utcnow())
    book.available = False
    db.session.add(borrow)
    db.session.commit()
    return jsonify({
        "status": "success",
        "message": "Mượn sách thành công!",
        "book_id": book.id,
        "borrow_id": borrow.id
    })

@app.route("/return", methods=["POST"])
def return_book():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Chưa đăng nhập"}), 401

    data = get_json_dict()
    if data is None:                                         # FIX DEF-10
        return bad_request("Dữ liệu không hợp lệ")

    book_id = data.get("book_id")

    # Giữ nguyên hành vi int(book_id) để bảo lưu lỗi nhẹ DEF-11 làm minh chứng báo cáo
    try:
        book_id = int(book_id)
    except Exception:
        return jsonify({"status": "error", "message": "book_id không hợp lệ"}), 400

    record = BorrowRecord.query.filter_by(
        user_id=session["user_id"],
        book_id=book_id,
        returned=False
    ).first()

    if not record:
        return jsonify({"status": "error", "message": "Không tìm thấy sách đã mượn"}), 400

    record.returned = True
    record.return_date = datetime.utcnow()

    book = db.session.get(Book, book_id)
    if book:
        book.available = True

    db.session.commit()
    return jsonify({"status": "success", "message": "Trả sách thành công!"}), 200

@app.route("/api/user/borrowed-count", methods=["GET"])
def get_borrowed_count():
    if "user_id" not in session:
        return jsonify({"count": 0})

    user_id = session["user_id"]
    count = BorrowRecord.query.filter_by(user_id=user_id, returned=False).count()
    return jsonify({"count": count})

@app.route("/api/user/borrowed-books", methods=["GET"])
def get_borrowed_books():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Chưa đăng nhập"}), 401

    user_id = session["user_id"]
    records = BorrowRecord.query.filter_by(
        user_id=user_id,
        returned=False
    ).join(Book, BorrowRecord.book_id == Book.id).all()

    borrowed_books = []
    for record in records:
        borrowed_books.append({
            "book_id": record.book.id,
            "title": record.book.title,
            "author": record.book.author,
            "image": record.book.image,
            "borrow_date": record.borrow_date.isoformat() if record.borrow_date else None,
            "borrow_id": record.id
        })

    return jsonify({
        "status": "success",
        "books": borrowed_books
    })

# ===================== CHATBOT =====================
@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/chat", methods=["POST"])
def chat():
    data = get_json_dict()                                   # FIX DEF-10
    if data is None:
        return jsonify({"error": "Message is required"}), 400

    raw_msg = data.get("message")
    if not isinstance(raw_msg, str) or not raw_msg.strip():
        return jsonify({"error": "Message is required"}), 400

    msg = raw_msg.strip()
    if msg.lower() in ("xin chào", "hello", "hi"):
        session["chat_history"] = []
        return jsonify({
            "reply": "Xin chào mình là Trợ lý ảo UniLib! Mình có thể giúp gì cho bạn?",
            "confidence": 1.0,
            "source": "greeting"
        }), 200

    # 1. Tách từ khóa quan trọng để tìm theo cả Tên sách và Tác giả
    stop_words = {"tôi", "muốn", "tìm", "sách", "về", "của", "tác", "giả", "biết", "thêm", "thông", "tin", "có", "không", "là", "gì"}
    keywords = [w for w in msg.replace("-", " ").split() if w.lower() not in stop_words and len(w) > 1]

    books = []
    if keywords:
        filters = []
        for kw in keywords[:4]:
            filters.append(Book.title.ilike(f"%{kw}%"))
            filters.append(Book.author.ilike(f"%{kw}%"))
        books = Book.query.filter(or_(*filters)).limit(10).all()

    if not books:
        books = Book.query.filter_by(available=True).limit(10).all()

    books_list = [
        f"- Tên: {b.title} | Tác giả: {b.author} | Trạng thái: {'Còn sách' if b.available else 'Đang được mượn'} | Mô tả: {(b.description or '')[:120]}"
        for b in books
    ]
    books_context = "\n".join(books_list) if books_list else "Chưa có dữ liệu sách."

    # 2. Gửi kèm lịch sử trò chuyện gần đây từ session cho Gemini
    history = session.get("chat_history", [])
    history_text = "\n".join([f"{h['role']}: {h['text']}" for h in history[-4:]])
    prompt_with_history = f"Lịch sử trò chuyện gần đây:\n{history_text}\n\nNgười dùng vừa nhắn: {msg}" if history_text else msg

    reply, confidence, source = ask_gemini(prompt_with_history, books_context)

    # 3. Lưu lượt hội thoại vào session
    history.append({"role": "Khách", "text": msg})
    history.append({"role": "Trợ lý UniLib", "text": reply})
    session["chat_history"] = history[-6:]

    return jsonify({
        "reply": reply,
        "confidence": round(confidence, 3),
        "source": source
    }), 200

# ===================== STATIC FILES =====================
@app.route("/")
def serve_index():
    return send_from_directory(os.path.join(BASE_DIR, "../frontend"), "SignUp_LogIn_Form.html")

@app.route("/<path:path>")
def serve_static_files(path):
    return send_from_directory(os.path.join(BASE_DIR, "../frontend"), path)

# ===================== MAIN =====================
if __name__ == "__main__":
    print("UniLib backend running on http://localhost:3000")
    app.run(host="0.0.0.0", port=3000, debug=True)
