from fastapi.testclient import TestClient

from backend.api import app


client = TestClient(app)


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == "Klyrith AI API is running."


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_api_routes_are_registered():
    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    expected_routes = [
        "/auth/signup",
        "/auth/login",
        "/auth/me",
        "/chat",
        "/conversations",
        "/conversations/{conversation_id}/messages",
        "/documents/upload",
        "/documents",
        "/documents/{document_id}",
        "/health",
    ]

    for route in expected_routes:
        assert route in paths


def test_chat_requires_authentication():
    response = client.post(
        "/chat",
        json={"message": "Hello"}
    )

    assert response.status_code == 401


def test_conversation_creation_requires_authentication():
    response = client.post("/conversations")

    assert response.status_code == 401


def test_conversation_listing_requires_authentication():
    response = client.get("/conversations")

    assert response.status_code == 401


def test_conversation_messages_require_authentication():
    response = client.get("/conversations/1/messages")

    assert response.status_code == 401


def test_document_listing_requires_authentication():
    response = client.get("/documents")

    assert response.status_code == 401


def test_document_details_require_authentication():
    response = client.get("/documents/test-document")

    assert response.status_code == 401


def test_document_deletion_requires_authentication():
    response = client.delete("/documents/test-document")

    assert response.status_code == 401


def test_document_upload_requires_authentication():
    response = client.post(
        "/documents/upload",
        files={
            "file": (
                "test.txt",
                b"Test document",
                "text/plain"
            )
        }
    )

    assert response.status_code == 401


def test_user_profile_requires_authentication():
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_invalid_bearer_token_is_rejected():
    response = client.get(
        "/documents",
        headers={
            "Authorization": "Bearer invalid-token"
        }
    )

    assert response.status_code == 401