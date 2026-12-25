"""Sends push notifications through Expo, which passes them on to Apple and Google.

https://docs.expo.dev/push-notifications/sending-notifications/
"""

import logging
import time

import httpx2

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
# Expo takes at most 100 messages at a time.
BATCH_SIZE = 100
REQUEST_SECONDS = 5
# Stop well before Lambda's own limit of 30 seconds, so the app always gets an answer.
TOTAL_SECONDS = 15


def post_messages(
    client: httpx2.Client, messages: list[dict], deadline: float
) -> httpx2.Response | None:
    """Sends one request, and tries once more if Expo is busy or can't be reached."""
    for attempt in range(2):
        if attempt:
            time.sleep(1)
        if time.monotonic() > deadline - REQUEST_SECONDS:
            break
        try:
            response = client.post(EXPO_PUSH_URL, json=messages)
        except httpx2.TransportError as exc:
            logger.warning("Could not reach Expo: %s", type(exc).__name__)
            continue
        if response.status_code != 429 and response.status_code < 500:
            return response
        logger.warning("Expo answered with status %s", response.status_code)
    return None


def send_batch(client: httpx2.Client, messages: list[dict], deadline: float) -> list[dict]:
    """Returns one ticket for each message, in the same order."""
    response = post_messages(client, messages, deadline)
    if response is not None and response.is_success:
        try:
            tickets = response.json()["data"]
        except (ValueError, KeyError, TypeError):
            tickets = None
        if isinstance(tickets, list) and len(tickets) == len(messages):
            return tickets
        logger.warning("Expo's answer was not in the expected form")
    elif response is not None and len(messages) > 1:
        # One bad token, such as one from another app, makes Expo refuse the whole request.
        # Send them one by one, so that the good ones still arrive.
        return [send_batch(client, [message], deadline)[0] for message in messages]
    elif response is not None:
        logger.warning("Expo refused a notification with status %s", response.status_code)
    return [{"status": "error"}] * len(messages)


def send_push(messages: list[dict]) -> list[dict]:
    """Sends the notifications and returns Expo's ticket for each. Never raises for failures.

    A ticket with the status "ok" means that Expo accepted the message, not that it arrived.
    """
    deadline = time.monotonic() + TOTAL_SECONDS
    tickets = []
    with httpx2.Client(timeout=REQUEST_SECONDS) as client:
        for start in range(0, len(messages), BATCH_SIZE):
            tickets += send_batch(client, messages[start : start + BATCH_SIZE], deadline)
    return tickets


def phone_is_gone(ticket: dict) -> bool:
    """The app was removed from the phone, or its notifications were turned off."""
    return (ticket.get("details") or {}).get("error") == "DeviceNotRegistered"
