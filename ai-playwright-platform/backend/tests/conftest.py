"""
pytest 配置文件
"""
import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db


@pytest.fixture(scope='function')
def app_context():
    """应用上下文"""
    with app.app_context():
        yield


@pytest.fixture(scope='function')
def _db():
    """数据库 fixture"""
    with app.app_context():
        db.create_all()
        yield db
        db.session.remove()
        db.drop_all()