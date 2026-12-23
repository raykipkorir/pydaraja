"""Shared test helpers."""

import json
from unittest.mock import patch

import pytest
from requests import Response

CONFIG = {
    "api_host": "https://daraja.test",
    "consumer_key": "key",
    "consumer_secret": "secret",
    "business_shortcode": "174379",
    "passkey": "passkey",
    "callback_url": "https://callback.test",
    "account_reference": "SAF",
}
INITIATOR = {
    "initiator_name": "testapiuser",
    "security_credential": "credential",
    "result_url": "https://app.test/result",
    "queue_timeout_url": "https://app.test/timeout",
}
OK = {"ResponseCode": "0"}


def make_response(status=200, body=OK):
    response = Response()
    response.status_code = status
    content = body if isinstance(body, str) else json.dumps(body)
    response._content = content.encode()
    return response


def token(value="token-1"):
    return make_response(body={"access_token": value, "expires_in": "3599"})


@pytest.fixture
def http():
    """Mock HTTP calls and sleeping, with a clock that tests can move."""
    with (
        patch("pydaraja.requests.get", return_value=token()) as get,
        patch("pydaraja.requests.post", return_value=make_response()) as post,
        patch("time.sleep") as sleep,
        patch("time.time", return_value=1000.0) as clock,
    ):
        yield type(
            "Http", (), {"get": get, "post": post, "sleep": sleep, "clock": clock}
        )
