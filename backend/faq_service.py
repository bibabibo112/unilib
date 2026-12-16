import json
import os
import re
from difflib import SequenceMatcher
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

# ================= CẤU HÌNH GEMINI API =================
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
gemini_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

# ================= DỮ LIỆU FAQ CỤC BỘ =================
DATA_PATH = os.path.join(os.path.dirname(__file__), "instance", "faq.json")
print(f"🔍 Đang tìm faq.json tại: {DATA_PATH}")


def get_default_faq():
    return [
        {"question": "mượn sách", "answer": "Tìm sách và bấm Mượn sách."},
        {"question": "trả sách", "answer": "Vào mục Đã mượn, bấm Trả."},
        {"question": "thời gian mượn", "answer": "30 ngày."},
    ]


def load_faq():
    try:
        if not os.path.exists(DATA_PATH):
            print(f"❌ Không tìm thấy file: {DATA_PATH}")
            return get_default_faq()
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            print(f"✅ Đã tải {len(data)} câu hỏi từ faq.json")
            return data
    except Exception as e:
        print(f"❌ Lỗi đọc faq.json: {e}")
        return get_default_faq()


FAQ_DATA = load_faq()


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(
        r"[^0-9a-záàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ\s]",
        " ",
        text,
    )
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str):
    return set(normalize(text).split())


def char_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def token_overlap(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta.intersection(tb)) / len(ta.union(tb))


def combined_similarity(user_msg: str, question: str) -> float:
    s_char = char_similarity(user_msg, question)
    s_tok = token_overlap(user_msg, question)
    score = 0.6 * s_char + 0.4 * s_tok

    u_norm = normalize(user_msg)
    q_norm = normalize(question)
    if u_norm and q_norm and (u_norm in q_norm or q_norm in u_norm):
        score += 0.15

    return min(score, 1.0)


def find_best_answer(user_message: str, threshold: float = 0.4):
    if not FAQ_DATA:
        return None, 0.0

    best_score = 0.0
    best_answer = None
    for item in FAQ_DATA:
        score = combined_similarity(user_message, item["question"])
        if score > best_score:
            best_score = score
            best_answer = item["answer"]

    if best_score >= threshold:
        return best_answer, best_score
    return None, 0.0


def ask_gemini(user_message: str, books_context: str = ""):
    """
    Gọi Gemini 2.5 Flash làm Trợ lý Thủ thư UniLib.
    Tự động fallback về find_best_answer() nếu chưa có API Key hoặc lỗi mạng.
    """
    if gemini_client:
        faq_rules = "\n".join(
            f"- {item['question']}: {item['answer']}" for item in FAQ_DATA[:25]
        )
        system_prompt = (
            "Bạn là Trợ lý Ảo Thủ thư thông minh của hệ thống thư viện UniLib (Đại học Công nghiệp Hà Nội). "
            "Hãy trả lời ngắn gọn, tự nhiên, lịch sự bằng tiếng Việt.\n"
            f"Quy định thư viện UniLib:\n{faq_rules}\n"
            f"Một số sách hiện có trong thư viện:\n{books_context}\n"
            "Nếu người dùng hỏi ngoài phạm vi sách, thư viện hoặc học tập, hãy từ chối khéo léo."
        )
        try:
            response = gemini_client.models.generate_content(
                model="gemini-3.5-flash-lite",                
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.4,
                    max_output_tokens=350,
                ),
            )
            if response and response.text:
                return response.text.strip(), 0.95, "gemini"
        except Exception as e:
            print(f"⚠️ Lỗi gọi Gemini API, chuyển sang FAQ cục bộ: {e}")

    # Fallback về bộ FAQ tĩnh nếu không có Gemini
    ans, score = find_best_answer(user_message, threshold=0.4)
    if ans:
        return ans, score, "local"
    return "Xin lỗi, hiện tại mình chưa có dữ liệu cho câu hỏi này.", 0.0, "local"
