import os
import time
import unittest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class TestUniLibUIAutomation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Khởi tạo trình duyệt Chrome
        options = webdriver.ChromeOptions()
        options.add_argument("--window-size=1366,768")
        # options.add_argument("--headless")  # Bỏ comment dòng này nếu muốn chạy ngầm không mở cửa sổ trình duyệt
        cls.driver = webdriver.Chrome(options=options)
        cls.wait = WebDriverWait(cls.driver, 10)
        cls.base_url = "http://localhost:3000"
        
        # Tạo thư mục lưu ảnh chụp minh chứng
        os.makedirs("screenshots", exist_ok=True)
        
        # Tạo username ngẫu nhiên theo timestamp để tránh trùng lặp khi chạy lại nhiều lần
        cls.test_user = f"user_{int(time.time())}"
        cls.test_pass = "123456"

    @classmethod
    def tearDownClass(cls):
        time.sleep(2)
        cls.driver.quit()

    def take_screenshot(self, name):
        self.driver.save_screenshot(f"screenshots/{name}.png")

    def test_01_register_and_login(self):
        """UI_01: Kiểm thử tự động luồng Đăng ký và Đăng nhập trên giao diện"""
        driver = self.driver
        driver.get(f"{self.base_url}/SignUp_LogIn_Form.html")

        try:
            # 1. Chuyển sang form Đăng ký (nếu form mặc định là Đăng nhập)
            sign_up_btn = self.wait.until(EC.element_to_be_clickable((By.ID, "signUp")))
            sign_up_btn.click()
            time.sleep(1)

            # 2. Nhập thông tin đăng ký
            reg_user = driver.find_element(By.CSS_SELECTOR, ".sign-up-container input[type='text']")
            reg_email = driver.find_element(By.CSS_SELECTOR, ".sign-up-container input[type='email']")
            reg_pass = driver.find_element(By.CSS_SELECTOR, ".sign-up-container input[type='password']")
            submit_reg = driver.find_element(By.CSS_SELECTOR, ".sign-up-container button")

            reg_user.send_keys(self.test_user)
            reg_email.send_keys(f"{self.test_user}@gmail.com")
            reg_pass.send_keys(self.test_pass)
            submit_reg.click()
            time.sleep(1.5)

            # 3. Nhập thông tin Đăng nhập
            login_user = driver.find_element(By.CSS_SELECTOR, ".sign-in-container input[type='text']")
            login_pass = driver.find_element(By.CSS_SELECTOR, ".sign-in-container input[type='password']")
            submit_login = driver.find_element(By.CSS_SELECTOR, ".sign-in-container button")

            login_user.clear()
            login_user.send_keys(self.test_user)
            login_pass.clear()
            login_pass.send_keys(self.test_pass)
            submit_login.click()

            # 4. Xác minh chuyển hướng về trang chủ index.html
            self.wait.until(EC.url_contains("index.html"))
            self.assertIn("index.html", driver.current_url)
            self.take_screenshot("UI_01_Login_Success")
        except Exception as e:
            self.take_screenshot("UI_01_Login_FAIL")
            raise e

    def test_02_search_book_google_api(self):
        """UI_02: Kiểm thử tự động chức năng Tìm kiếm sách qua Google Books API"""
        driver = self.driver
        driver.get(f"{self.base_url}/web/index.html")
        try:
            search_input = self.wait.until(EC.presence_of_element_located((By.ID, "searchInput")))
            search_input.clear()
            search_input.send_keys("Python")
            search_input.send_keys(Keys.RETURN)

            # Đợi danh sách kết quả sách hiển thị
            books = self.wait.until(EC.presence_of_all_elements_located((By.CLASS_NAME, "book-card")))
            self.assertGreater(len(books), 0, "Không hiển thị kết quả sách từ API")
            self.take_screenshot("UI_02_Search_Python")
        except Exception as e:
            self.take_screenshot("UI_02_Search_FAIL")
            raise e

    def test_03_borrow_book_workflow(self):
        """UI_03: Kiểm thử tự động luồng Mượn sách và kiểm tra cập nhật menu Đã mượn"""
        driver = self.driver
        try:
            # Click nút Mượn sách trên thẻ sách đầu tiên tìm được
            borrow_btns = self.wait.until(EC.presence_of_all_elements_located((By.XPATH, "//button[contains(text(), 'Mượn sách')]")))
            borrow_btns[0].click()
            time.sleep(1.5)

            # Xử lý alert xác nhận (nếu trình duyệt bật popup alert)
            try:
                alert = driver.switch_to.alert
                alert_text = alert.text
                alert.accept()
                self.assertIn("thành công", alert_text.lower())
            except:
                pass

            # Kiểm tra bộ đếm sách đã mượn trên thanh điều hướng tăng lên 1
            count_badge = self.wait.until(EC.presence_of_element_located((By.ID, "borrowedCount")))
            self.assertEqual(count_badge.text.strip(), "1")
            self.take_screenshot("UI_03_Borrow_Success")
        except Exception as e:
            self.take_screenshot("UI_03_Borrow_FAIL")
            raise e

    def test_04_deposit_qr_payment(self):
        """UI_04: Kiểm thử tự động tạo mã QR Đặt cọc trên trang payment.html"""
        driver = self.driver
        driver.get(f"{self.base_url}/web/payment.html")

        try:
            name_input = self.wait.until(EC.presence_of_element_located((By.ID, "fullName")))
            amount_input = driver.find_element(By.ID, "amount")
            generate_btn = driver.find_element(By.ID, "generateQrBtn")

            name_input.send_keys("Nguyễn Đắc Minh")
            amount_input.send_keys("50000")
            generate_btn.click()

            # Xác minh hình ảnh mã QR được hiển thị
            qr_img = self.wait.until(EC.visibility_of_element_located((By.ID, "qrImage")))
            self.assertTrue(qr_img.is_displayed())
            self.take_screenshot("UI_04_QR_Generated")
        except Exception as e:
            self.take_screenshot("UI_04_QR_FAIL")
            raise e

    def test_05_chatbot_interaction(self):
        """UI_05: Kiểm thử tự động hỏi đáp Trợ lý ảo AI Chatbot"""
        driver = self.driver
        driver.get(f"{self.base_url}/web/index.html")

        try:
            # Mở khung chatbox (nếu đang đóng)
            chat_toggle = self.wait.until(EC.element_to_be_clickable((By.ID, "chatbotToggle")))
            chat_toggle.click()
            time.sleep(0.5)

            chat_input = driver.find_element(By.ID, "chatInput")
            chat_send = driver.find_element(By.ID, "sendChatBtn")

            chat_input.send_keys("thời gian mượn sách")
            chat_send.click()
            time.sleep(1.5)

            # Kiểm tra tin nhắn phản hồi mới nhất từ bot
            bot_messages = driver.find_elements(By.CLASS_NAME, "bot-message")
            last_reply = bot_messages[-1].text
            self.assertIn("14 ngày", last_reply)
            self.take_screenshot("UI_05_Chatbot_Reply")
        except Exception as e:
            self.take_screenshot("UI_05_Chatbot_FAIL")
            raise e

if __name__ == "__main__":
    unittest.main(verbosity=2)