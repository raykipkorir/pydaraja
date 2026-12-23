"""B2C tests. The samples are from Daraja's documentation."""

import pickle

import pytest
import requests

from pydaraja import MpesaPaymentGateway
from pydaraja.constants import B2cPaymentType
from pydaraja.exceptions import (
    DarajaError,
    InvalidPaymentAmountError,
    InvalidPhoneNumberError,
    MissingSettingError,
    PaymentOutcomeUnknownError,
)
from pydaraja.results import InitiatorResponse, parse_result

from .conftest import CONFIG, INITIATOR, make_response, token

PAYMENT_ID = "600997_Test_32et3241ed8yu"
ACCEPTED = {
    "ConversationID": "AG_20240706_20106e9209f64bebd05b",
    "OriginatorConversationID": PAYMENT_ID,
    "ResponseCode": "0",
    "ResponseDescription": "Accept the service request successfully.",
}


@pytest.fixture
def mpesa(http):
    http.post.return_value = make_response(body=ACCEPTED)
    return MpesaPaymentGateway(**CONFIG, **INITIATOR)


def pay(mpesa, **kwargs):
    return mpesa.send_b2c_payment(
        "0705912645", 10, originator_conversation_id=PAYMENT_ID, **kwargs
    )


def test_request(http, mpesa):
    response = pay(mpesa)
    call = http.post.call_args.kwargs
    assert call["url"] == "https://daraja.test/mpesa/b2c/v3/paymentrequest"
    assert call["json"] == {
        "OriginatorConversationID": PAYMENT_ID,
        "InitiatorName": "testapiuser",
        "SecurityCredential": "credential",
        "CommandID": "BusinessPayment",
        "Amount": 10,
        "PartyA": "174379",
        "PartyB": "254705912645",
        "Remarks": "OK",
        "QueueTimeOutURL": "https://app.test/timeout",
        "ResultURL": "https://app.test/result",
    }
    assert isinstance(response, InitiatorResponse)
    assert response.originator_conversation_id == PAYMENT_ID


def test_optional_details(http, mpesa):
    pay(
        mpesa,
        payment_type=B2cPaymentType.SALARY,
        remarks="June pay",
        occasion="Payday",
    )
    payload = http.post.call_args.kwargs["json"]
    assert payload["CommandID"] == "SalaryPayment"
    assert payload["Remarks"] == "June pay"
    assert payload["Occassion"] == "Payday"


def test_generated_ids_are_unique(http, mpesa):
    mpesa.send_b2c_payment("0705912645", 10)
    mpesa.send_b2c_payment("0705912645", 10)
    first, second = (
        call.kwargs["json"]["OriginatorConversationID"]
        for call in http.post.call_args_list
    )
    assert first and second and first != second


def test_input_is_checked_before_sending(http, mpesa):
    with pytest.raises(InvalidPhoneNumberError):
        mpesa.send_b2c_payment("123", 10)
    with pytest.raises(InvalidPaymentAmountError):
        mpesa.send_b2c_payment("0705912645", 0)
    with pytest.raises(DarajaError, match="can't be empty"):
        mpesa.send_b2c_payment("0705912645", 10, originator_conversation_id="")
    for remarks in ("x", "x" * 101):
        with pytest.raises(DarajaError, match="remarks"):
            pay(mpesa, remarks=remarks)
    with pytest.raises(DarajaError, match="occasion"):
        pay(mpesa, occasion="x" * 101)
    http.post.assert_not_called()


def test_initiator_settings_are_required(http):
    with pytest.raises(MissingSettingError, match="initiator_name"):
        pay(MpesaPaymentGateway(**CONFIG))
    http.post.assert_not_called()


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_server_error_is_unknown_and_never_resent(http, mpesa, status):
    http.post.return_value = make_response(status, "<html>error</html>")
    with pytest.raises(PaymentOutcomeUnknownError, match=PAYMENT_ID) as caught:
        pay(mpesa)
    assert caught.value.originator_conversation_id == PAYMENT_ID
    assert caught.value.status_code == status
    assert http.post.call_count == 1


@pytest.mark.parametrize("error", [requests.ReadTimeout, requests.ConnectionError])
def test_network_error_is_unknown_and_never_resent(http, mpesa, error):
    http.post.side_effect = error("network")
    with pytest.raises(PaymentOutcomeUnknownError) as caught:
        pay(mpesa)
    assert caught.value.originator_conversation_id == PAYMENT_ID
    assert caught.value.status_code is None
    assert isinstance(caught.value.__cause__, error)
    assert http.post.call_count == 1


def test_generated_id_is_on_the_error(http, mpesa):
    http.post.side_effect = requests.ReadTimeout("slow")
    with pytest.raises(PaymentOutcomeUnknownError) as caught:
        mpesa.send_b2c_payment("0705912645", 10)
    sent = http.post.call_args.kwargs["json"]["OriginatorConversationID"]
    assert caught.value.originator_conversation_id == sent


def test_duplicate_id_means_daraja_already_has_the_payment(http, mpesa):
    body = {
        "errorCode": "500.002.1001",
        "errorMessage": "Duplicate OriginatorConversationID.",
    }
    http.post.return_value = make_response(500, body)
    with pytest.raises(PaymentOutcomeUnknownError) as caught:
        pay(mpesa)
    assert caught.value.error_code == "500.002.1001"
    assert http.post.call_count == 1


@pytest.mark.parametrize("body", ["<html></html>", {}, {"ResponseCode": "1"}])
def test_unclear_reply_is_unknown(http, mpesa, body):
    http.post.return_value = make_response(body=body)
    with pytest.raises(PaymentOutcomeUnknownError):
        pay(mpesa)


def test_bad_request_was_not_paid(http, mpesa):
    body = {
        "errorCode": "400.002.02",
        "errorMessage": "Bad Request - Invalid InitiatorName",
    }
    http.post.return_value = make_response(400, body)
    with pytest.raises(DarajaError, match="InitiatorName") as caught:
        pay(mpesa)
    assert not isinstance(caught.value, PaymentOutcomeUnknownError)


@pytest.mark.parametrize("failure", [requests.ReadTimeout("slow"), None])
def test_failing_to_get_a_token_is_not_an_unknown_payment(http, mpesa, failure):
    http.clock.return_value += 4000
    http.get.side_effect = failure
    http.get.return_value = make_response(503, "busy")
    with pytest.raises((requests.ReadTimeout, DarajaError)) as caught:
        pay(mpesa)
    assert not isinstance(caught.value, PaymentOutcomeUnknownError)
    http.post.assert_not_called()


def test_rejected_token_is_replaced_and_the_same_id_is_sent(http, mpesa):
    rejected = {"errorCode": "404.001.03", "errorMessage": "Invalid Access Token"}
    http.get.return_value = token("token-2")
    http.post.side_effect = [make_response(404, rejected), make_response(body=ACCEPTED)]
    pay(mpesa)
    ids = [
        call.kwargs["json"]["OriginatorConversationID"]
        for call in http.post.call_args_list
    ]
    assert ids == [PAYMENT_ID, PAYMENT_ID]


def test_unknown_outcome_error_can_be_pickled():
    error = PaymentOutcomeUnknownError(
        "lost", originator_conversation_id="1", status_code=503, error_code="x"
    )
    copy = pickle.loads(pickle.dumps(error))
    assert str(copy) == "lost"
    assert copy.originator_conversation_id == "1"
    assert (copy.status_code, copy.error_code) == (503, "x")


def test_failed_payment_result():
    result = parse_result(
        {
            "Result": {
                "ResultType": 0,
                "ResultCode": 2001,
                "ResultDesc": "The initiator information is invalid.",
                "OriginatorConversationID": PAYMENT_ID,
                "TransactionID": "SG722NMVXQ",
            }
        }
    )
    assert not result.succeeded
    assert result.result_code == "2001"
    assert result.originator_conversation_id == PAYMENT_ID
