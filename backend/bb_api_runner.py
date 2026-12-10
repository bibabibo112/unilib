"""
bb_api_runner.py - KIỂM THỬ HỘP ĐEN MỨC API cho UniLib (nhóm 14)

Cách làm: mỗi ca kiểm thử nạp app.py mới (CSDL tạm, sạch), rồi gửi các request HTTP y như
trình duyệt gửi (cùng đường dẫn, cùng JSON, cookie phiên được giữ). Chỉ so sánh phản hồi
nhìn thấy từ bên ngoài với kết quả mong đợi trong tài liệu; không dùng kiến thức mã nguồn
để quyết định Pass/Fail.

Đặt file này cùng thư mục với app.py, faq_service.py, wb_common.py rồi chạy:
    python bb_api_runner.py            -> in kết quả và ghi results_bb.json
"""
import json
import time
import wb_common

BOOK_COUNT = 0


class Browser:
    """Một 'người dùng' có cookie phiên riêng; ghi lại mọi request để làm bằng chứng."""

    def __init__(self, app, log):
        self.c, self.log = app.test_client(), log

    def _do(self, method, path, payload):
        t0 = time.perf_counter()
        r = getattr(self.c, method)(path, json=payload) if payload is not None else getattr(self.c, method)(path)
        ms = (time.perf_counter() - t0) * 1000
        body = r.get_json(silent=True)
        shown = json.dumps(body, ensure_ascii=False) if body is not None else f"<{r.mimetype}>"
        self.log.append(f"{method.upper()} {path} {json.dumps(payload, ensure_ascii=False) if payload is not None else ''} -> {r.status_code} {shown[:230]} ({ms:.0f} ms)")
        return r.status_code, (body or {}), ms

    def post(self, path, **payload):
        return self._do("post", path, payload)

    def get(self, path):
        return self._do("get", path, None)


def book(n):
    """Payload mượn sách y như index.html gửi (lấy từ kết quả Google Books)."""
    return dict(title=f"Python Programming {n}", author="Guido van Rossum",
                image=f"https://books.example/{n}.jpg", isbn=f"97800000000{n}")


def signup(b, user="student01", pw="123456"):
    b.post("/register", username=user, email=f"{user}@gmail.com", password=pw)


def signup_login(b, user="student01", pw="123456"):
    signup(b, user, pw)
    return b.post("/login", username=user, password=pw)


# ----------------------------------------------------------------------------------------
# Mỗi hàm trả (đạt?, mô tả kết quả thực tế)
# ----------------------------------------------------------------------------------------
def auth_01(env, b):
    s, d, _ = b.post("/register", username="student01", email="student01@gmail.com", password="123456")
    s2, d2, _ = b.post("/login", username="student01", password="123456")
    ok = s == 201 and d.get("message") == "Đăng ký thành công!" and s2 == 200
    return ok, f"HTTP {s}, \"{d.get('message')}\"; đăng nhập lại bằng tài khoản vừa tạo: HTTP {s2}"

def auth_02(env, b):
    signup(b)
    s, d, _ = b.post("/register", username="student01", email="student01@gmail.com", password="123456")
    return s == 400 and d.get("message") == "Tên người dùng đã tồn tại!", f"HTTP {s}, \"{d.get('message')}\""

def auth_03(env, b):
    signup(b)
    s, d, _ = b.post("/login", username="student01", password="123456")
    s2, d2, _ = b.get("/check-auth")
    ok = s == 200 and d.get("message") == "Đăng nhập thành công!" and s2 == 200
    return ok, f"HTTP {s}, \"{d.get('message')}\"; /check-auth: HTTP {s2}, username={d2.get('username')}"

def auth_04(env, b):
    signup(b)
    s, d, _ = b.post("/login", username="student01", password="wrongpass")
    s2, _, _ = b.get("/check-auth")
    return s == 401 and d.get("message") == "Sai mật khẩu!" and s2 == 401, f"HTTP {s}, \"{d.get('message')}\"; /check-auth sau đó: HTTP {s2} (chưa có phiên)"

def auth_05(env, b):
    s, d, _ = b.post("/login", username="khongtontai", password="123456")
    return s in (400, 401) and bool(d.get("message")), f"HTTP {s}, \"{d.get('message')}\""

def auth_06(env, b):
    s, d, _ = b.post("/register", username="", email="a@b.com", password="123456")
    return s == 400, f"HTTP {s}, \"{d.get('message')}\""

def auth_07(env, b):
    s, d, _ = b.post("/register", username="student01", email="a@b.com", password="")
    return s == 400, f"HTTP {s}, \"{d.get('message')}\""

def auth_08(env, b):
    s, d, _ = b.post("/register", username="   ", email="a@b.com", password="123456")
    return s == 400, f"HTTP {s}, \"{d.get('message')}\" (username chỉ gồm khoảng trắng bị chấp nhận)" if s != 400 else f"HTTP {s}"

def auth_09(env, b):
    env.app.config["TESTING"] = False
    signup(b)
    s, d, _ = b.post("/login", username="student01")          # thiếu password
    return s < 500, f"HTTP {s}" + (" (lỗi máy chủ, phản hồi không phải JSON)" if s >= 500 else f", \"{d.get('message')}\"")

def auth_10(env, b):
    signup(b)
    s, d, _ = b.post("/login", username="' OR '1'='1", password="x")
    s2, _, _ = b.get("/check-auth")
    return s in (400, 401) and s2 == 401, f"HTTP {s}, \"{d.get('message')}\"; /check-auth: HTTP {s2}"

def auth_11(env, b):
    signup_login(b)
    s, d, _ = b.post("/logout")
    s2, _, _ = b.get("/check-auth")
    return s == 200 and s2 == 401, f"/logout: HTTP {s}; /check-auth sau đăng xuất: HTTP {s2}"

def auth_12(env, b):
    s, d, _ = b.get("/check-auth")
    return s == 401, f"HTTP {s}"


def borrow_01(env, b):
    signup_login(b)
    s, d, _ = b.post("/borrow", **book(1))
    c, dc, _ = b.get("/api/user/borrowed-count")
    l, dl, _ = b.get("/api/user/borrowed-books")
    other = Browser(env.app, b.log); signup_login(other, "student02")
    s2, d2, _ = other.post("/borrow", **book(1))              # cờ available phải đã là False
    ok = (s == 200 and d.get("message") == "Mượn sách thành công!" and dc.get("count") == 1
          and len(dl.get("books", [])) == 1 and s2 == 400)
    return ok, (f"HTTP {s}, \"{d.get('message')}\"; số sách đang mượn = {dc.get('count')}; "
                f"người khác mượn cùng cuốn: HTTP {s2} \"{d2.get('message')}\" (sách đã bị khóa)")

def borrow_02(env, b):
    signup_login(b)
    b.post("/borrow", **book(1))
    s, d, _ = b.post("/borrow", **book(1))
    c, dc, _ = b.get("/api/user/borrowed-count")
    return (s == 400 and d.get("message") == "Bạn đã mượn sách này rồi!" and dc.get("count") == 1), \
        f"HTTP {s}, \"{d.get('message')}\"; số sách đang mượn vẫn = {dc.get('count')}"

def borrow_03(env, b):
    signup_login(b)
    res = [b.post("/borrow", **book(i))[0] for i in (1, 2, 3)]
    s, d, _ = b.post("/borrow", **book(4))
    c, dc, _ = b.get("/api/user/borrowed-count")
    ok = res == [200, 200, 200] and s == 400 and "3 cuốn" in str(d.get("message"))
    return ok, f"3 cuốn đầu: HTTP {res}; cuốn thứ 4: HTTP {s}, \"{d.get('message')}\"; số sách đang mượn = {dc.get('count')}"

def borrow_04(env, b):
    signup_login(b)
    res = [b.post("/borrow", **book(i))[0] for i in (1, 2, 3)]
    c, dc, _ = b.get("/api/user/borrowed-count")
    return res == [200, 200, 200] and dc.get("count") == 3, f"3 cuốn liên tiếp: HTTP {res}; số sách đang mượn = {dc.get('count')}"

def borrow_05(env, b):
    s, d, _ = b.post("/borrow", **book(1))
    return s == 401 and d.get("message") == "Chưa đăng nhập", f"HTTP {s}, \"{d.get('message')}\""

def borrow_06(env, b):
    signup_login(b)
    s1, d1, _ = b.post("/borrow", title="Python")
    s2, d2, _ = b.post("/borrow", author="Guido")
    return s1 == 400 and s2 == 400, f"thiếu tác giả: HTTP {s1} \"{d1.get('message')}\"; thiếu tên sách: HTTP {s2} \"{d2.get('message')}\""

def borrow_07(env, b):
    signup_login(b, "student01")
    b.post("/borrow", **book(1))
    other = Browser(env.app, b.log); signup_login(other, "student02")
    s, d, _ = other.post("/borrow", **book(1))
    return s == 400, f"người dùng thứ hai mượn cuốn đang bị giữ: HTTP {s}, \"{d.get('message')}\""

def borrow_08(env, b):
    signup_login(b)
    s, d, _ = b.post("/borrow", **book(1)); bid = d.get("book_id")
    r, dr, _ = b.post("/return", book_id=bid)
    s3, d3, _ = b.post("/borrow", **book(1))
    c, dc, _ = b.get("/api/user/borrowed-count")
    ok = s == 200 and r == 200 and s3 == 200 and dc.get("count") == 1
    return ok, f"mượn: {s}, trả: {r}, mượn lại: {s3}; số sách đang mượn = {dc.get('count')}"

def return_01(env, b):
    signup_login(b)
    s, d, _ = b.post("/borrow", **book(1)); bid = d.get("book_id")
    r, dr, _ = b.post("/return", book_id=bid)
    c, dc, _ = b.get("/api/user/borrowed-count")
    l, dl, _ = b.get("/api/user/borrowed-books")
    other = Browser(env.app, b.log); signup_login(other, "student02")
    s2, d2, _ = other.post("/borrow", **book(1))              # cờ available phải True lại
    ok = r == 200 and dr.get("message") == "Trả sách thành công!" and dc.get("count") == 0 and dl.get("books") == [] and s2 == 200
    return ok, (f"HTTP {r}, \"{dr.get('message')}\"; số sách đang mượn = {dc.get('count')}; "
                f"người khác mượn lại cuốn này: HTTP {s2} (sách khả dụng trở lại)")

def return_02(env, b):
    signup_login(b)
    s, d, _ = b.post("/return", book_id=1)
    return s == 400, f"HTTP {s}, \"{d.get('message')}\""

def return_03(env, b):
    signup_login(b, "student01")
    s, d, _ = b.post("/borrow", **book(1)); bid = d.get("book_id")
    other = Browser(env.app, b.log); signup_login(other, "student02")
    r, dr, _ = other.post("/return", book_id=bid)
    c, dc, _ = b.get("/api/user/borrowed-count")
    return r == 400 and dc.get("count") == 1, f"người khác trả hộ: HTTP {r}, \"{dr.get('message')}\"; phiếu mượn gốc vẫn còn (count={dc.get('count')})"

def return_04(env, b):
    signup_login(b)
    s, d, _ = b.post("/borrow", **book(1)); bid = d.get("book_id")
    r1, _, _ = b.post("/return", book_id=bid)
    r2, d2, _ = b.post("/return", book_id=bid)
    return r1 == 200 and r2 == 400, f"lần 1: HTTP {r1}; lần 2: HTTP {r2}, \"{d2.get('message')}\""

def return_05(env, b):
    s, d, _ = b.post("/return", book_id=1)
    return s == 401, f"HTTP {s}, \"{d.get('message')}\""

def return_06(env, b):
    signup_login(b)
    s1, d1, _ = b.post("/return", book_id="abc")
    s2, d2, _ = b.post("/return")
    return s1 == 400 and s2 == 400, f"book_id='abc': HTTP {s1}; thiếu book_id: HTTP {s2}"

def misc_01(env, b):
    s, d, _ = b.get("/api/user/borrowed-count")
    s2, d2, _ = b.get("/api/user/borrowed-books")
    return s == 200 and d.get("count") == 0 and s2 == 401, f"borrowed-count: HTTP {s} {d}; borrowed-books: HTTP {s2}"


def chat_01(env, b):
    s, d, _ = b.post("/chat", message="xin chào")
    s2, d2, _ = b.post("/chat", message="XIN CHÀO")
    want = "Xin chào mình là Trợ lý ảo UniLib! Mình có thể giúp gì cho bạn?"
    return d.get("reply") == want and d2.get("reply") == want, f"HTTP {s}, \"{d.get('reply')}\"; viết hoa: \"{d2.get('reply')[:40]}...\""

def chat_02(env, b):
    s, d, ms = b.post("/chat", message="thời gian mượn sách")
    ok = str(d.get("reply", "")).startswith("Thời gian mượn sách phổ biến là 14 ngày") and d.get("confidence", 0) >= 0.30 and ms < 1000
    return ok, f"HTTP {s}, confidence={d.get('confidence'):.3f}, {ms:.0f} ms, trả lời: \"{str(d.get('reply'))[:60]}...\""

def chat_03(env, b):
    s, d, _ = b.post("/chat", message="thời tiết hôm nay thế nào")
    want = "Xin lỗi, hiện tại mình chưa có dữ liệu cho câu hỏi này."
    return d.get("reply") == want, f"HTTP {s}, confidence={d.get('confidence'):.3f}, trả lời: \"{str(d.get('reply'))[:70]}...\""

def chat_04(env, b):
    r = [b.post("/chat", message=m) for m in ("", "   ")]
    return all(s == 400 for s, _, _ in r), f"rỗng: HTTP {r[0][0]} {r[0][1]}; toàn khoảng trắng: HTTP {r[1][0]}"

def chat_05(env, b):
    s, d, _ = b.post("/chat", message="mượn sách")
    return s == 200 and d.get("source") == "local" and d.get("confidence", 0) >= 0.30, f"HTTP {s}, source={d.get('source')}, confidence={d.get('confidence'):.3f}"

def chat_06(env, b):
    env.app.config["TESTING"] = False
    s, d, _ = b.post("/chat", message=123)
    return s == 400, f"HTTP {s}" + (" (lỗi máy chủ)" if s >= 500 else "")

def chat_07(env, b):
    s, d, _ = b.post("/chat", message="wifi")
    return d.get("source") == "local" and "wifi" in str(d.get("reply")).lower(), f"HTTP {s}, confidence={d.get('confidence'):.3f}, source={d.get('source')}"

def chat_08(env, b):
    s, d, _ = b.post("/chat", message="Thư viện có wifi miễn phí không?")
    return d.get("source") == "local" and "wifi" in str(d.get("reply")).lower(), f"HTTP {s}, confidence={d.get('confidence'):.3f}"


# (mã, tham chiếu tài liệu, module, kỹ thuật, các bước, dữ liệu vào, kết quả mong đợi, hàm, mức độ nếu Fail, ghi chú)
CASES = [
 ("BB_AUTH_01", "Hộp đen BB_AUTH_01; IT01", "Xác thực", "EP", "POST /register với tài khoản mới; đăng nhập lại", "student01 / student01@gmail.com / 123456", "201, \"Đăng ký thành công!\"", auth_01, "", "Dữ liệu vào đã bổ sung Email vì form đăng ký bắt buộc ô này (tài liệu thiếu)."),
 ("BB_AUTH_02", "Hộp đen BB_AUTH_02", "Xác thực", "EP", "Đăng ký lần hai cùng username", "student01 (đã tồn tại)", "400, \"Tên người dùng đã tồn tại!\"", auth_02, "", ""),
 ("BB_AUTH_03", "Hộp đen BB_AUTH_03; IT01", "Xác thực", "EP / State", "Đăng nhập đúng rồi gọi /check-auth", "student01 / 123456", "200, \"Đăng nhập thành công!\", có phiên", auth_03, "", "Việc chuyển sang index.html là hành vi giao diện, chưa thực thi."),
 ("BB_AUTH_04", "Hộp đen BB_AUTH_04; IT02", "Xác thực", "EP", "Đăng nhập sai mật khẩu", "student01 / wrongpass", "401, \"Sai mật khẩu!\", không có phiên", auth_04, "", ""),
 ("BB_AUTH_05", "Bổ sung (EP)", "Xác thực", "EP", "Đăng nhập tài khoản không tồn tại", "khongtontai / 123456", "Báo lỗi 4xx kèm thông báo", auth_05, "", ""),
 ("BB_AUTH_06", "Bổ sung (EP)", "Xác thực", "EP", "Đăng ký với username rỗng", "username = \"\"", "400, từ chối", auth_06, "", ""),
 ("BB_AUTH_07", "Bổ sung (EP)", "Xác thực", "EP", "Đăng ký với password rỗng", "password = \"\"", "400, từ chối", auth_07, "", ""),
 ("BB_AUTH_08", "Bổ sung (EP)", "Xác thực", "EP", "Đăng ký với username chỉ gồm khoảng trắng (gọi thẳng API)", "username = \"   \"", "400, từ chối", auth_08, "Thấp", "Giao diện đã trim() trước khi gửi nên người dùng thường không gặp; lỗi xuất hiện khi gọi API trực tiếp (Postman)."),
 ("BB_AUTH_09", "Bổ sung (EP)", "Xác thực", "EP", "Đăng nhập tài khoản có thật nhưng không gửi password (gọi thẳng API)", "{username: student01}", "Lỗi 4xx dạng JSON, không được sập 500", auth_09, "Trung bình", "Giao diện luôn gửi password nên chủ yếu ảnh hưởng khi gọi API trực tiếp."),
 ("BB_AUTH_10", "Bổ sung (EP)", "Xác thực", "EP", "Đăng nhập với chuỗi kiểu SQL injection", "' OR '1'='1", "Từ chối, không tạo phiên", auth_10, "", ""),
 ("BB_AUTH_11", "Chiến lược 1.2 (Đăng xuất)", "Xác thực", "State", "Đăng nhập, gọi /logout, rồi /check-auth", "-", "/logout 200; /check-auth 401", auth_11, "", "Nút Đăng xuất trên giao diện lại không gọi /logout (đọc mã index.html), xem Lỗi trong báo cáo."),
 ("BB_AUTH_12", "Chiến lược 1.2 (check-auth)", "Xác thực", "EP", "Gọi /check-auth khi chưa đăng nhập", "-", "401", auth_12, "", ""),

 ("BB_BORROW_01", "Hộp đen BB_BORROW_01; TC_ST_01; IT03", "Mượn - Trả", "State", "Đăng nhập, mượn sách khả dụng; kiểm tra danh sách và thử mượn bằng tài khoản khác", "Sách \"Python Programming 1\"", "200, \"Mượn sách thành công!\"; Đã mượn = 1; sách bị khóa với người khác", borrow_01, "", ""),
 ("BB_BORROW_02", "Hộp đen BB_BORROW_02; TC_ST_02; AT02", "Mượn - Trả", "State", "Mượn lại đúng cuốn mình đang giữ", "Cùng cuốn vừa mượn", "400, \"Bạn đã mượn sách này rồi!\"; không tạo thêm phiếu", borrow_02, "Cao", ""),
 ("BB_BORROW_03", "Hộp đen BB_BORROW_03; AT03", "Mượn - Trả", "BVA", "Đã mượn 3 cuốn, mượn tiếp cuốn thứ 4", "4 cuốn khác nhau", "400, \"Bạn đã đạt giới hạn số sách mượn tối đa (3 cuốn)\"", borrow_03, "Cao", ""),
 ("BB_BORROW_04", "Bổ sung (BVA)", "Mượn - Trả", "BVA", "Mượn đúng 3 cuốn (biên trên cho phép)", "3 cuốn khác nhau", "Cả 3 đều thành công; Đã mượn = 3", borrow_04, "", ""),
 ("BB_BORROW_05", "Bổ sung (EP)", "Mượn - Trả", "EP", "Mượn sách khi chưa đăng nhập", "-", "401, \"Chưa đăng nhập\"", borrow_05, "", ""),
 ("BB_BORROW_06", "Bổ sung (EP)", "Mượn - Trả", "EP", "Mượn thiếu tên sách hoặc thiếu tác giả", "{title} / {author}", "400, \"Thiếu thông tin sách\"", borrow_06, "", ""),
 ("BB_BORROW_07", "Bổ sung (State)", "Mượn - Trả", "State", "Người thứ hai mượn cuốn đang bị người thứ nhất giữ", "-", "400, báo sách không khả dụng", borrow_07, "", ""),
 ("BB_BORROW_08", "Bổ sung (State)", "Mượn - Trả", "State", "Chu trình mượn, trả, mượn lại cùng một cuốn", "-", "Cả 3 thao tác thành công; Đã mượn = 1", borrow_08, "", ""),
 ("BB_RETURN_01", "Hộp đen BB_RETURN_01; TC_ST_03; IT04", "Mượn - Trả", "State", "Mượn rồi trả; kiểm tra danh sách và mượn lại bằng tài khoản khác", "book_id vừa mượn", "200, \"Trả sách thành công!\"; Đã mượn = 0; sách khả dụng trở lại", return_01, "", "Hộp thoại xác nhận khi bấm Trả là hành vi giao diện, chưa thực thi."),
 ("BB_RETURN_02", "Bổ sung (EP)", "Mượn - Trả", "EP", "Trả cuốn chưa mượn", "book_id = 1", "400, \"Không tìm thấy sách đã mượn\"", return_02, "", ""),
 ("BB_RETURN_03", "Bổ sung (EP)", "Mượn - Trả", "EP", "Người khác trả hộ cuốn của mình", "-", "400; phiếu mượn gốc không đổi", return_03, "", ""),
 ("BB_RETURN_04", "Bổ sung (State)", "Mượn - Trả", "State", "Trả cùng một cuốn hai lần", "-", "Lần 1: 200; lần 2: 400", return_04, "", ""),
 ("BB_RETURN_05", "Bổ sung (EP)", "Mượn - Trả", "EP", "Trả sách khi chưa đăng nhập", "-", "401", return_05, "", ""),
 ("BB_RETURN_06", "Bổ sung (EP)", "Mượn - Trả", "EP", "Trả với book_id không hợp lệ hoặc thiếu", "\"abc\" / (không có)", "400, \"book_id không hợp lệ\"", return_06, "", ""),
 ("BB_MISC_01", "Bổ sung", "Mượn - Trả", "EP", "Lấy số sách và danh sách đã mượn khi chưa đăng nhập", "-", "count = 0; danh sách: 401", misc_01, "", ""),

 ("BB_CHAT_01", "Hộp đen BB_CHAT_01", "Chatbot", "EP", "Gửi lời chào (thường và viết hoa)", "\"xin chào\" / \"XIN CHÀO\"", "\"Xin chào mình là Trợ lý ảo UniLib! Mình có thể giúp gì cho bạn?\"", chat_01, "", "Lời chào mở đầu hiển thị trên giao diện lại ghi \"trợ lý AI của Thư viện\" (khác tên)."),
 ("BB_CHAT_02", "Hộp đen BB_CHAT_02; AT04", "Chatbot", "EP", "Hỏi thời gian mượn sách, đo thời gian phản hồi", "\"thời gian mượn sách\"", "Trả lời 14 ngày (theo faq.json), confidence >= 0.30, dưới 1 giây", chat_02, "", "Đã đổi dữ liệu vào theo tài liệu hộp đen mới (trước đây là \"mượn sách được bao lâu\")."),
 ("BB_CHAT_03", "Hộp đen BB_CHAT_03", "Chatbot", "EP", "Hỏi câu ngoài phạm vi thư viện", "\"thời tiết hôm nay thế nào\"", "\"Xin lỗi, hiện tại mình chưa có dữ liệu cho câu hỏi này.\"", chat_03, "Cao", ""),
 ("BB_CHAT_04", "Bổ sung (EP)", "Chatbot", "EP", "Gửi tin nhắn rỗng hoặc toàn khoảng trắng", "\"\" / \"   \"", "400, \"Message is required\"", chat_04, "", ""),
 ("BB_CHAT_05", "IT05", "Chatbot", "EP", "Hỏi bằng cụm từ khóa ngắn", "\"mượn sách\"", "Trả lời từ FAQ, confidence >= 0.30", chat_05, "", ""),
 ("BB_CHAT_06", "Bổ sung (EP)", "Chatbot", "EP", "Gửi message không phải chuỗi (gọi thẳng API)", "{message: 123}", "400, không được sập 500", chat_06, "Thấp", "Giao diện luôn gửi chuỗi nên chủ yếu ảnh hưởng khi gọi API trực tiếp."),
 ("BB_CHAT_07", "Bổ sung (EP)", "Chatbot", "EP", "Hỏi bằng một từ khóa", "\"wifi\"", "Trả lời về wifi từ FAQ", chat_07, "", ""),
 ("BB_CHAT_08", "Bổ sung (EP)", "Chatbot", "EP", "Hỏi đúng nguyên văn một câu trong FAQ", "\"Thư viện có wifi miễn phí không?\"", "Trả lời về wifi, confidence cao", chat_08, "", ""),
]

NOT_RUN = [
 ("BB_SEARCH_01", "Hộp đen BB_SEARCH_01; ST02", "Tìm kiếm", "EP", "Nhập \"Python\", bấm kính lúp", "\"Python\"", "Danh sách sách liên quan từ Google Books API", "Cần trình duyệt và kết nối Internet tới Google Books API."),
 ("BB_SEARCH_02", "Hộp đen BB_SEARCH_02", "Tìm kiếm", "EP", "Nhập từ khóa không tồn tại", "\"xyz123abcd\"", "\"Không tìm thấy sách nào.\"", "Cần trình duyệt và Google Books API. Đọc mã: nhánh !data.items hiển thị đúng thông báo này."),
 ("BB_SEARCH_03", "Hộp đen BB_SEARCH_03", "Tìm kiếm", "EP", "Click thẻ sách", "Click chuột", "Popup có bìa, tác giả, ngày xuất bản, mô tả, nút Đọc trực tuyến", "Cần trình duyệt. Đọc mã: popup có đủ các thành phần."),
 ("BB_PAY_01", "Hộp đen BB_PAY_01; ST04", "Thanh toán cọc", "EP", "Tạo mã QR với họ tên và số tiền hợp lệ", "Nguyễn Văn A / 50.000", "Sinh mã QR và bảng tóm tắt", "Chưa có payment.html và payment.js để đánh giá."),
 ("BB_PAY_02", "Hộp đen BB_PAY_02; TC_ST_04", "Thanh toán cọc", "State", "Bấm \"Tôi đã thanh toán\"", "-", "Ghi nhận giao dịch cọc", "Chưa có mã nguồn; app.py không có API lưu giao dịch cọc nên cần xác nhận nơi lưu."),
 ("TC_BVA_01", "Kỹ thuật TC_BVA_01", "Thanh toán cọc", "BVA", "Số tiền cọc tối thiểu", "10.000", "Tạo QR thành công", "Chưa có mã nguồn payment."),
 ("TC_BVA_02", "Kỹ thuật TC_BVA_02", "Thanh toán cọc", "BVA", "Sát biên dưới", "10.001", "Tạo QR thành công", "Chưa có mã nguồn payment."),
 ("TC_BVA_03", "Kỹ thuật TC_BVA_03", "Thanh toán cọc", "BVA", "Số tiền tối đa", "5.000.000", "Tạo QR thành công", "Chưa có mã nguồn payment."),
 ("TC_BVA_04", "Bổ sung (BVA)", "Thanh toán cọc", "BVA", "Sát biên trên", "4.999.999", "Tạo QR thành công", "Ca bổ sung: tài liệu chưa có."),
 ("TC_BVA_05", "Bổ sung (BVA)", "Thanh toán cọc", "BVA", "Vượt biên trên", "5.000.001", "Báo lỗi vượt mức tối đa", "Ca bổ sung: tài liệu chưa có biên trên."),
 ("TC_EP_01", "Kỹ thuật TC_EP_01", "Thanh toán cọc", "EP/BVA", "Dưới tối thiểu", "9.999", "Báo lỗi: tối thiểu 10.000 VNĐ", "Chưa có mã nguồn payment."),
 ("TC_EP_02", "Kỹ thuật TC_EP_02", "Thanh toán cọc", "EP/BVA", "Bằng 0", "0", "Báo lỗi nhập số tiền hợp lệ", "Chưa có mã nguồn payment."),
 ("TC_EP_03", "Kỹ thuật TC_EP_03", "Thanh toán cọc", "EP", "Số tiền âm", "-50000", "Không cho nhập hoặc báo lỗi", "Chưa có mã nguồn payment."),
 ("TC_EP_04", "Kỹ thuật TC_EP_04", "Thanh toán cọc", "EP", "Ký tự chữ vào ô số tiền", "abc@#$", "Chặn ký tự hoặc báo lỗi định dạng", "Chưa có mã nguồn payment."),
 ("AT01", "Chiến lược AT01", "Giao diện", "UAT", "Mở index.html trên điện thoại và laptop", "-", "Giao diện co giãn, không vỡ chữ", "Cần thiết bị hoặc trình duyệt thật."),
]


def run_all():
    out = []
    for (cid, ref, mod, tech, steps, inp, exp, fn, sev, note) in CASES:
        env = wb_common.load_app()
        env.app.config["TESTING"] = False
        log = []
        b = Browser(env.app, log)
        try:
            ok, actual = fn(env, b)
        except Exception as e:                       # lỗi của chính ca kiểm thử
            ok, actual = False, f"Ca kiểm thử gặp ngoại lệ: {e!r}"
        out.append(dict(id=cid, ref=ref, module=mod, technique=tech, steps=steps, input=inp, expected=exp,
                        actual=actual, result="Pass" if ok else "Fail", severity="" if ok else sev,
                        note=note, evidence=log))
    for (cid, ref, mod, tech, steps, inp, exp, why) in NOT_RUN:
        out.append(dict(id=cid, ref=ref, module=mod, technique=tech, steps=steps, input=inp, expected=exp,
                        actual="Chưa thực thi", result="Chưa thực thi", severity="", note=why, evidence=[]))
    return out


if __name__ == "__main__":
    res = run_all()
    json.dump(res, open("results_bb.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in res:
        print(f"{r['id']:14} {r['result']:14} {r['actual'][:110]}")
    from collections import Counter
    print(Counter(r["result"] for r in res))