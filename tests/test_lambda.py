"""Checks that the app answers the kind of event a Lambda function URL sends."""

import json

from app.lambda_handler import handler


def call(path, headers=None):
    event = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"host": "abc.lambda-url.ap-south-1.on.aws", **(headers or {})},
        "requestContext": {
            "http": {
                "method": "GET",
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
            },
            "stage": "$default",
        },
        "isBase64Encoded": False,
    }
    response = handler(event, None)
    return response["statusCode"], json.loads(response["body"])


def test_health():
    assert call("/health") == (200, {"status": "ok"})


def test_database(database):
    assert call("/health/db")[0] == 200


def test_login_is_required():
    assert call("/api/v1/me")[0] == 401
