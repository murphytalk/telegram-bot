#!/usr/bin/env python3
"""
Example: How to send messages via the REST API from your other apps.
"""

import requests

BASE_URL = "http://localhost:8000"

def send_message(chat_id: str, text: str):
    """Send a message through the bot."""
    resp = requests.post(
        f"{BASE_URL}/send",
        json={"chat_id": chat_id, "text": text}
    )
    resp.raise_for_status()
    return resp.json()

def health_check():
    """Check bot status."""
    resp = requests.get(f"{BASE_URL}/health")
    resp.raise_for_status()
    return resp.json()

if __name__ == "__main__":
    # Example usage
    print("Health check:", health_check())
    # print(send_message("123456789", "Hello from my app!"))
