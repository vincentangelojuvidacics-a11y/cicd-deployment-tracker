"""Posts messages to a Webex Teams room through the Webex Messages API."""

import os

import requests

WEBEX_MESSAGES_URL = "https://webexapis.com/v1/messages"


class WebexError(Exception):
    """Raised when a Webex message cannot be sent."""


def get_settings():
    """Read the token and room ID from environment variables.

    Secrets never live in the code or the repository: set
    WEBEX_TOKEN and WEBEX_ROOM_ID in your shell, .env file or Jenkins.
    """
    token = os.environ.get("WEBEX_TOKEN")
    room_id = os.environ.get("WEBEX_ROOM_ID")
    if not token or not room_id:
        raise WebexError("Set WEBEX_TOKEN and WEBEX_ROOM_ID to send Webex messages.")
    return token, room_id


def send_message(markdown, token=None, room_id=None):
    """Send a Markdown message to the room and return the message ID."""
    if token is None or room_id is None:
        token, room_id = get_settings()
    response = requests.post(
        WEBEX_MESSAGES_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={"roomId": room_id, "markdown": markdown},
        timeout=10,
    )
    if response.status_code != 200:
        raise WebexError(f"Webex returned HTTP {response.status_code}: {response.text}")
    return response.json().get("id")
