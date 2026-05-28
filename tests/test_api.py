import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_read_root():
    """Test root endpoint returns HTML"""
    response = client.get("/")
    assert response.status_code == 200
    assert "PDF Crypto-Stego" in response.text


def test_get_status():
    """Test status endpoint"""
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert "service" in data
    assert data["service"] == "PDF Crypto-Stego v2.1"


def test_register_user():
    """Test user registration"""
    response = client.post(
        "/api/register",
        data={"username": "testuser", "password": "testpass123"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


def test_register_duplicate_user():
    """Test registering duplicate user fails"""
    # First registration
    client.post(
        "/api/register",
        data={"username": "duplicateuser", "password": "testpass123"}
    )
    
    # Second registration should fail
    response = client.post(
        "/api/register",
        data={"username": "duplicateuser", "password": "testpass123"}
    )
    assert response.status_code == 400


def test_login():
    """Test user login"""
    # Register first
    client.post(
        "/api/register",
        data={"username": "loginuser", "password": "testpass123"}
    )
    
    # Login
    response = client.post(
        "/api/login",
        data={"username": "loginuser", "password": "testpass123"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "token" in data


def test_login_wrong_password():
    """Test login with wrong password"""
    response = client.post(
        "/api/login",
        data={"username": "loginuser", "password": "wrongpassword"}
    )
    assert response.status_code == 401


def test_send_pdf_without_auth():
    """Test sending PDF without authentication fails"""
    response = client.post(
        "/api/send",
        data={"recipient_username": "someone"},
        files={"file": (b"fake pdf content")}
    )
    assert response.status_code == 401


def test_inbox_without_auth():
    """Test accessing inbox without authentication fails"""
    response = client.get("/api/inbox")
    assert response.status_code == 401
