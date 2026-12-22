"""STK push response tests."""

import pickle

import pytest
from requests import Response

from pydaraja import MpesaPaymentGateway
from pydaraja.exceptions import DarajaError
from pydaraja.results import StkPushResponse, StkPushStatus

from .conftest import CONFIG, make_response

ACCEPTED = {
    "MerchantRequestID": "2654-4b64-97ff-b827b542881d3130",
    "CheckoutRequestID": "ws_CO_1007202409152617172396192",
    "ResponseCode": "0",
    "ResponseDescription": "Success. Request accepted for processing",
    "CustomerMessage": "Success. Request accepted for processing",
}
PAID = {
    "ResponseCode": "0",
    "ResponseDescription": "The service request has been accepted successfully",
    "MerchantRequestID": "22205-34066-1",
    "CheckoutRequestID": "ws_CO_13012021093521236557",
    "ResultCode": "0",
    "ResultDesc": "The service request is processed successfully.",
}


@pytest.fixture
def push(http):
    def send(body):
        http.post.return_value = make_response(body=body)
        return MpesaPaymentGateway(**CONFIG).trigger_stk_push("0700000000", 1)

    return send


@pytest.fixture
def query(http):
    def send(body):
        http.post.return_value = make_response(body=body)
        return MpesaPaymentGateway(**CONFIG).query_stk_push("ws_CO_1")

    return send


def test_stk_push_response_fields(push):
    response = push(ACCEPTED)
    assert isinstance(response, StkPushResponse)
    assert response.merchant_request_id == ACCEPTED["MerchantRequestID"]
    assert response.checkout_request_id == ACCEPTED["CheckoutRequestID"]
    assert response.response_code == "0"
    assert response.response_description == ACCEPTED["ResponseDescription"]
    assert response.customer_message == ACCEPTED["CustomerMessage"]


def test_paid_status(query):
    status = query(PAID)
    assert isinstance(status, StkPushStatus)
    assert status.succeeded
    assert status.result_code == "0"
    assert status.result_description == PAID["ResultDesc"]
    assert status.checkout_request_id == PAID["CheckoutRequestID"]


@pytest.mark.parametrize("code", ["1032", 1032])
def test_unpaid_status(query, code):
    status = query({**PAID, "ResultCode": code, "ResultDesc": "Request cancelled"})
    assert not status.succeeded
    assert status.result_code == "1032"


def test_numeric_success_code_is_paid(query):
    assert query({**PAID, "ResultCode": 0}).succeeded


def test_still_a_requests_response(push):
    response = push(ACCEPTED)
    assert isinstance(response, Response)
    assert response.status_code == 200
    assert response.ok
    assert response.json() == ACCEPTED
    assert "CheckoutRequestID" in response.text


def test_response_can_be_pickled(push):
    response = pickle.loads(pickle.dumps(push(ACCEPTED)))
    assert response.checkout_request_id == ACCEPTED["CheckoutRequestID"]
    assert response.json() == ACCEPTED


@pytest.mark.parametrize("body", [{}, "<html></html>", "[]"])
def test_missing_checkout_request_id_raises_only_when_read(push, body):
    response = push(body)
    assert response.merchant_request_id is None
    with pytest.raises(DarajaError, match="CheckoutRequestID") as caught:
        _ = response.checkout_request_id
    assert caught.value.status_code == 200


def test_missing_result_code_is_not_reported_as_unpaid(query):
    with pytest.raises(DarajaError, match="ResultCode"):
        _ = query({"ResponseCode": "0"}).succeeded
