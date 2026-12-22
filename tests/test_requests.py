"""Token refresh, retry and payload tests."""

import base64
import json
from unittest.mock import patch

import pytest
from requests import Response

from pydaraja import MpesaPaymentGateway, exceptions
from pydaraja.constants import (
    CLIENT_ERROR_CODES,
    DarajaErrorMessages,
    TransactionType,
)
from pydaraja.exceptions import (
    ClientError,
    DarajaError,
    IdempotencyError,
    InvalidAccountReferenceError,
    InvalidCallbackUrlError,
    InvalidCheckoutRequestIdError,
    InvalidCredentialsError,
    InvalidPaymentAmountError,
    InvalidPhoneNumberError,
)

CONFIG = {
    "api_host": "https://daraja.test",
    "consumer_key": "key",
    "consumer_secret": "secret",
    "business_shortcode": "174379",
    "passkey": "passkey",
    "callback_url": "https://callback.test",
    "account_reference": "SAF",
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


def test_token_is_reused_until_it_nears_expiry(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    mpesa.query_stk_push("ws_CO_1")
    assert http.get.call_count == 1

    http.get.return_value = token("token-2")
    http.clock.return_value = 1000.0 + 3599 - 30
    mpesa.query_stk_push("ws_CO_1")

    assert http.get.call_count == 2
    headers = http.post.call_args.kwargs["headers"]
    assert headers["Authorization"] == "Bearer token-2"


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_server_errors_are_retried_with_growing_delays(http, status):
    mpesa = MpesaPaymentGateway(**CONFIG)
    failure = make_response(status, "<html>Bad gateway</html>")
    http.post.side_effect = [failure, failure, failure, make_response()]

    assert mpesa.query_stk_push("ws_CO_1").status_code == 200

    delays = [call.args[0] for call in http.sleep.call_args_list]
    assert delays == [
        pytest.approx(1, rel=0.11),
        pytest.approx(2, rel=0.11),
        pytest.approx(4, rel=0.11),
    ]


def test_persistent_server_error_raises(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(503, "unavailable")

    with pytest.raises(DarajaError, match="503"):
        mpesa.query_stk_push("ws_CO_1")
    assert http.post.call_count == 5
    assert http.sleep.call_count == 4


def test_idempotency_error_is_not_retried(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(
        500,
        {
            "errorCode": "500.001.1001",
            "errorMessage": "Unable to lock subscriber, a transaction is already "
            "in process for the current subscriber",
        },
    )

    with pytest.raises(IdempotencyError):
        mpesa.query_stk_push("ws_CO_1")
    assert http.post.call_count == 1


def test_token_request_is_retried(http):
    http.get.side_effect = [make_response(503, "unavailable"), token()]
    assert MpesaPaymentGateway(**CONFIG)._access_token == "token-1"


def test_persistent_token_server_error_raises(http):
    http.get.return_value = make_response(503, "unavailable")
    with pytest.raises(DarajaError, match="Failed to get access token"):
        MpesaPaymentGateway(**CONFIG)


def test_bad_token_credentials_are_not_retried(http):
    http.get.return_value = make_response(400, "")
    with pytest.raises(ClientError):
        MpesaPaymentGateway(**CONFIG)
    assert http.get.call_count == 1


@pytest.mark.parametrize(
    "call",
    [
        lambda mpesa: mpesa.trigger_stk_push("0700000000", 1),
        lambda mpesa: mpesa.query_stk_push("ws_CO_1"),
    ],
)
def test_password_uses_the_payload_timestamp(http, call):
    mpesa = MpesaPaymentGateway(**CONFIG)
    with patch("pydaraja.datetime") as mock_datetime:
        # a second read of the clock would return a different value
        mock_datetime.now.return_value.strftime.side_effect = [
            "20260101000000",
            "20260101000001",
        ]
        call(mpesa)

    payload = http.post.call_args.kwargs["json"]
    decoded = base64.b64decode(payload["Password"]).decode()
    assert decoded == "174379passkey" + payload["Timestamp"]


def test_paybill_is_the_default(http):
    MpesaPaymentGateway(**CONFIG).trigger_stk_push("0700000000", 1)
    payload = http.post.call_args.kwargs["json"]
    assert payload["TransactionType"] == "CustomerPayBillOnline"
    assert payload["PartyB"] == "174379"


@pytest.mark.parametrize("phone_number", ["712345678", "110345678"])
def test_phone_number_without_a_prefix_gets_the_country_code(http, phone_number):
    MpesaPaymentGateway(**CONFIG).trigger_stk_push(phone_number, 1)
    payload = http.post.call_args.kwargs["json"]
    assert payload["PartyA"] == f"254{phone_number}"
    assert payload["PhoneNumber"] == f"254{phone_number}"


def test_buy_goods_pays_the_till(http):
    mpesa = MpesaPaymentGateway(
        **CONFIG, transaction_type=TransactionType.BUY_GOODS, till_number="555555"
    )
    mpesa.trigger_stk_push("0700000000", 1)
    payload = http.post.call_args.kwargs["json"]
    assert payload["TransactionType"] == "CustomerBuyGoodsOnline"
    assert payload["BusinessShortCode"] == "174379"
    assert payload["PartyB"] == "555555"


@pytest.mark.parametrize(
    "options",
    [
        {"transaction_type": TransactionType.BUY_GOODS},
        {"till_number": "555555"},
    ],
)
def test_till_number_must_match_transaction_type(http, options):
    with pytest.raises(ValueError, match="till_number"):
        MpesaPaymentGateway(**CONFIG, **options)


def test_account_reference_can_be_set_per_payment(http):
    mpesa = MpesaPaymentGateway(**CONFIG)

    mpesa.trigger_stk_push("0700000000", 1, account_reference="ORDER1042")
    assert http.post.call_args.kwargs["json"]["AccountReference"] == "ORDER1042"

    mpesa.trigger_stk_push("0700000000", 1)
    assert http.post.call_args.kwargs["json"]["AccountReference"] == "SAF"


def test_account_reference_of_12_characters_is_accepted(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    mpesa.trigger_stk_push("0700000000", 1, account_reference="A" * 12)
    assert http.post.call_args.kwargs["json"]["AccountReference"] == "A" * 12


@pytest.mark.parametrize("reference", ["", "A" * 13])
def test_invalid_account_reference_is_rejected_before_sending(http, reference):
    mpesa = MpesaPaymentGateway(**CONFIG)
    with pytest.raises(InvalidAccountReferenceError):
        mpesa.trigger_stk_push("0700000000", 1, account_reference=reference)

    mpesa.account_reference = reference
    with pytest.raises(InvalidAccountReferenceError):
        mpesa.trigger_stk_push("0700000000", 1)
    http.post.assert_not_called()


def test_unrecognised_bad_request_raises(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(
        400,
        {
            "errorCode": "400.002.02",
            "errorMessage": "Bad Request - Invalid BusinessShortCode",
        },
    )

    with pytest.raises(DarajaError, match="Invalid BusinessShortCode.*400"):
        mpesa.trigger_stk_push("0700000000", 1)
    assert http.post.call_count == 1


@pytest.mark.parametrize(
    ("message", "error"),
    [
        ("Bad Request - Invalid Amount", InvalidPaymentAmountError),
        ("Bad Request - Invalid PhoneNumber", InvalidPhoneNumberError),
        ("Bad Request - Invalid CallBackURL", InvalidCallbackUrlError),
    ],
)
def test_recognised_bad_requests_keep_their_own_exception(http, message, error):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(400, {"errorMessage": message})
    with pytest.raises(error):
        mpesa.trigger_stk_push("0700000000", 1)


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_stk_push_is_never_resent(http, status):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(status, "unavailable")

    with pytest.raises(DarajaError, match=str(status)):
        mpesa.trigger_stk_push("0700000000", 1)
    assert http.post.call_count == 1
    http.sleep.assert_not_called()


def test_every_exception_is_a_daraja_error():
    errors = [e for e in vars(exceptions).values() if isinstance(e, type)]
    assert len(errors) == 10
    assert all(issubclass(error, DarajaError) for error in errors)


@pytest.mark.parametrize(
    ("status", "body", "error_type"),
    [
        (400, {"errorCode": "400.002.02", "errorMessage": "Other"}, DarajaError),
        (
            400,
            {"errorCode": "400.002.02", "errorMessage": "Bad Request - Invalid Amount"},
            InvalidPaymentAmountError,
        ),
        (503, "<html>unavailable</html>", DarajaError),
    ],
)
def test_errors_carry_the_status_and_error_code(http, status, body, error_type):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(status, body)

    with pytest.raises(DarajaError) as caught:
        mpesa.trigger_stk_push("0700000000", 1)

    assert type(caught.value) is error_type
    assert caught.value.status_code == status
    expected = body["errorCode"] if isinstance(body, dict) else None
    assert caught.value.error_code == expected


def test_token_errors_carry_the_status(http):
    http.get.return_value = make_response(401, "")
    with pytest.raises(ClientError) as caught:
        MpesaPaymentGateway(**CONFIG)
    assert caught.value.status_code == 401


def test_validation_errors_have_no_status(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    with pytest.raises(DarajaError) as caught:
        mpesa.trigger_stk_push("123", 1)
    assert caught.value.status_code is None


@pytest.mark.parametrize(
    ("error", "error_type"),
    [
        (DarajaErrorMessages.WRONG_CREDENTIALS, InvalidCredentialsError),
        (
            DarajaErrorMessages.INVALID_CHECKOUT_REQUEST_ID,
            InvalidCheckoutRequestIdError,
        ),
    ],
)
@pytest.mark.parametrize("code", CLIENT_ERROR_CODES)
def test_client_errors_have_their_own_exception(http, code, error, error_type):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(
        500, {"errorCode": code, "errorMessage": error.value}
    )
    with pytest.raises(error_type) as caught:
        mpesa.query_stk_push("ws_CO_1")
    assert caught.value.status_code == 500
    assert caught.value.error_code == code


@pytest.mark.parametrize(
    "phone_number", ["0700000000", "254700000000", "+254700000000"]
)
def test_phone_number_is_sent_in_international_format(http, phone_number):
    MpesaPaymentGateway(**CONFIG).trigger_stk_push(phone_number, 1)
    payload = http.post.call_args.kwargs["json"]
    assert payload["PartyA"] == "254700000000"
    assert payload["PhoneNumber"] == "254700000000"


@pytest.mark.parametrize("amount", ["1", None, 1.5, 0, -1])
def test_invalid_amount_is_rejected_before_sending(http, amount):
    mpesa = MpesaPaymentGateway(**CONFIG)
    with pytest.raises(InvalidPaymentAmountError):
        mpesa.trigger_stk_push("0700000000", amount)
    http.post.assert_not_called()


def test_transaction_description_can_be_set_per_payment(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    mpesa.trigger_stk_push("0700000000", 1, transaction_description="Shoes")
    assert http.post.call_args.kwargs["json"]["TransactionDesc"] == "Shoes"
