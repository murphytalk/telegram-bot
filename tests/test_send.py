import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from main import app, app_telegram, SendMessageRequest
from config import MY_CHAT_ID, SUPER_GROUP_ID


@pytest.fixture
def client():
    """Create test client with mocked telegram app."""
    with patch("main.app_telegram") as mock_app:
        mock_bot = AsyncMock()
        mock_app.bot = mock_bot
        mock_app.updater = None

        with patch("main.send_msg", new_callable=AsyncMock) as mock_send_msg:
            with TestClient(app, raise_server_exceptions=False) as c:
                yield c, mock_app, mock_send_msg


class TestSendEndpoint:
    def test_send_message_success(self, client):
        """Test successful message send with valid topic."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"topic": "DailyFinReport", "text": "Test message"})

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["topic"] == "DailyFinReport"
        assert data["message_thread_id"] == 2
        mock_send_msg.assert_called_once()
        call_args = mock_send_msg.call_args
        assert call_args.kwargs["chat_id"] == SUPER_GROUP_ID
        assert call_args.kwargs["message"] == "Test message"
        assert call_args.kwargs["message_thread_id"] == 2

    def test_send_message_alert_topic(self, client):
        """Test sending message with Alert topic."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"topic": "Alert", "text": "Alert message"})

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["message_thread_id"] == 3
        mock_send_msg.assert_called_once()
        assert mock_send_msg.call_args.kwargs["message_thread_id"] == 3

    def test_send_message_invalid_topic(self, client):
        """Test sending message with invalid topic."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"topic": "InvalidTopic", "text": "Test"})

        assert response.status_code == 400
        data = response.json()
        assert "error" in data or "detail" in data
        assert "Invalid topic" in (data.get("error") or data.get("detail"))

    def test_send_message_missing_topic_to_group(self, client):
        """Test sending to group without topic returns 400."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"text": "Test message"})

        assert response.status_code == 400
        data = response.json()
        assert "topic is required" in data.get("detail", "")

    def test_send_message_missing_text(self, client):
        """Test sending message without text."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"topic": "DailyFinReport"})

        assert response.status_code == 422  # Validation error

    def test_send_message_send_msg_raises(self, client):
        """Test handling exception when send_msg raises."""
        c, mock_app, mock_send_msg = client
        mock_send_msg.side_effect = Exception("Telegram API error")

        response = c.post("/send", json={"topic": "DailyFinReport", "text": "Test"})

        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert "Telegram API error" in data["detail"]

    def test_send_to_me_success(self, client):
        """Test sending message to self (sendToMe=true)."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"sendToMe": True, "text": "Direct message to me"})

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["topic"] is None
        assert data["message_thread_id"] is None
        mock_send_msg.assert_called_once()
        call_args = mock_send_msg.call_args
        assert call_args.kwargs["chat_id"] == MY_CHAT_ID
        assert call_args.kwargs["message"] == "Direct message to me"
        assert call_args.kwargs["message_thread_id"] is None

    def test_send_to_me_with_topic(self, client):
        """Test sending to self with topic - topic should be ignored."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"sendToMe": True, "topic": "DailyFinReport", "text": "Direct with topic"})

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["topic"] is None  # topic ignored for sendToMe
        assert data["message_thread_id"] is None
        call_args = mock_send_msg.call_args
        assert call_args.kwargs["chat_id"] == MY_CHAT_ID

    def test_send_to_me_default_false(self, client):
        """Test that sendToMe defaults to false."""
        c, mock_app, mock_send_msg = client

        response = c.post("/send", json={"text": "Test"})

        # Without sendToMe, defaults to false, requires topic
        assert response.status_code == 400
        assert "topic is required" in response.json().get("detail", "")
