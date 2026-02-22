import pytest
import os
import subprocess
import time
import socket
import requests
from playwright.sync_api import sync_playwright, Page, expect


def find_free_port():
    """Find a free port on localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    """Start the FastAPI server for testing."""
    port = find_free_port()
    env = os.environ.copy()
    env["TESTING"] = "1"
    process = subprocess.Popen(
        ["python", "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    
    # Wait for server to be ready
    max_retries = 30
    for _ in range(max_retries):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            result = sock.connect_ex(('127.0.0.1', port))
            sock.close()
            if result == 0:
                break
        except:
            pass
        time.sleep(0.5)
    else:
        process.terminate()
        pytest.fail("Server failed to start")

    yield f"http://127.0.0.1:{port}"

    process.terminate()
    process.wait()


@pytest.fixture
def browser_page(server):
    """Create a browser page for testing."""
    # Clear messages before each test via API
    requests.post(f"{server}/test/clear-messages")
    
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/bin/google-chrome-stable",
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )
        page = browser.new_page()
        yield page
        browser.close()


class TestDashboardMessages:
    def test_send_message_appears_in_recent_messages(self, browser_page: Page, server):
        """Test that sending a message shows it in recent messages with first line and datetime."""
        page = browser_page
        
        # Navigate to dashboard
        page.goto(server)
        
        # Fill in the message form - use first line only for simplicity
        message_text = "Test message line 1"
        page.fill("textarea[name='text']", message_text)
        
        # Submit the form (select group + DailyFinReport topic by default)
        page.click("button:has-text('Send')")
        
        # Wait for the HTMX response
        page.wait_for_timeout(3000)
        
        # Manually refresh messages list (since HTMX only updates #send-result)
        page.click("text=Refresh")
        page.wait_for_timeout(1000)
        
        # Check that the first line appears in recent messages
        # The messages list has id="messages-list"
        recent_messages = page.locator("#messages-list .bg-gray-700").first
        expect(recent_messages).to_be_visible()
        
        # Verify first line is displayed (should be "Test message line 1")
        expect(recent_messages).to_contain_text("Test message line 1")
        
        # Verify datetime is displayed (should contain timestamp pattern)
        timestamp = recent_messages.locator(".text-gray-400").first
        expect(timestamp).to_be_visible()
        
        # Verify topic is shown (DailyFinReport is selected by default)
        topic_label = recent_messages.locator(".text-blue-400")
        expect(topic_label).to_contain_text("DailyFinReport")
        
        # Verify direction indicator shows "Sent to"
        expect(recent_messages).to_contain_text("Sent to")

    def test_send_alert_topic(self, browser_page: Page, server):
        """Test sending message with Alert topic."""
        page = browser_page
        
        page.goto(server)
        
        # Select Alert topic - use the radio button
        page.click("input[value='3']")
        
        # Send message
        page.fill("textarea[name='text']", "Alert message")
        page.click("button:has-text('Send')")
        
        page.wait_for_timeout(2000)
        
        # Refresh messages list
        page.click("text=Refresh")
        page.wait_for_timeout(1000)
        
        # Verify Alert topic is shown
        recent = page.locator("#messages-list .bg-gray-700").first
        expect(recent).to_contain_text("Alert message")
        expect(recent).to_contain_text("Topic: Alert")

    def test_send_to_me(self, browser_page: Page, server):
        """Test sending message to self (sendToMe)."""
        page = browser_page
        
        page.goto(server)
        
        # Select "Me" recipient - click on the radio button
        page.click("input[value='me']")
        
        # Topic should be optional now, leave empty
        page.fill("textarea[name='text']", "Direct message")
        page.click("button:has-text('Send')")
        
        page.wait_for_timeout(2000)
        
        # Refresh messages list
        page.click("text=Refresh")
        page.wait_for_timeout(1000)
        
        # Verify message appears (sent to my chat id)
        recent = page.locator("#messages-list .bg-gray-700").first
        expect(recent).to_contain_text("Direct message")
        # Topic should not be shown for direct messages
        expect(recent.locator(".text-blue-400")).to_have_count(0)

    def test_send_via_api(self, browser_page: Page, server):
        """Test that sending message via /send API appears in recent messages."""
        page = browser_page
        
        # Send message via API
        requests.post(f"{server}/send", json={
            "topic": "DailyFinReport",
            "text": "API message line 1\nSecond line"
        })
        
        # Navigate to dashboard
        page.goto(server)
        
        # Refresh messages list to see the new message
        page.click("text=Refresh")
        page.wait_for_timeout(1000)
        
        # Verify message appears at top
        recent = page.locator("#messages-list .bg-gray-700").first
        expect(recent).to_contain_text("API message line 1")
        expect(recent).to_contain_text("Topic: DailyFinReport")
        expect(recent).to_contain_text("Sent to")

    def test_send_via_api_to_me(self, browser_page: Page, server):
        """Test that sending message via /send API with sendToMe appears in recent messages."""
        page = browser_page
        
        # Send message via API to self
        requests.post(f"{server}/send", json={
            "sendToMe": True,
            "text": "Direct API message"
        })
        
        # Navigate to dashboard
        page.goto(server)
        
        # Refresh messages list
        page.click("text=Refresh")
        page.wait_for_timeout(1000)
        
        # Verify message appears
        recent = page.locator("#messages-list .bg-gray-700").first
        expect(recent).to_contain_text("Direct API message")
        # No topic for direct messages
        expect(recent.locator(".text-blue-400")).to_have_count(0)
