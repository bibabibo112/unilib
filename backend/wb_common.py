import os
import sys

# Đảm bảo đường dẫn import đúng thư mục backend
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db

class TestEnv:
    def __init__(self, app_instance):
        self.app = app_instance

def load_app():
    """Khởi tạo môi trường ứng dụng Flask với CSDL SQLite in-memory sạch cho mỗi ca test."""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.app_context():
        db.drop_all()
        db.create_all()
        
    return TestEnv(app)