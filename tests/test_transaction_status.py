"""Transaction status tests. The samples are from Daraja's documentation."""

import pytest

from pydaraja import MpesaPaymentGateway
from pydaraja.exceptions import DarajaError, MissingSettingError
from pydaraja.results import InitiatorResponse, parse_result

from .conftest import CONFIG, make_response, token

INITIATOR = {
    "initiator_name": "testapiuser",
    "security_credential": "credential",
    "result_url": "https://app.test/result",
    "queue_timeout_url": "https://app.test/timeout",
}
ACCEPTED = {
    "OriginatorConversationID": "1236-7134259-1",
    "ConversationID": "AG_20210709_1234409f86436c583e3f",
    "ResponseCode": "0",
    "ResponseDescription": "Accept the service request successfully.",
}


@pytest.fixture
def mpesa(http):
    http.post.return_value = make_response(body=ACCEPTED)
    return MpesaPaymentGateway(**CONFIG, **INITIATOR)


def test_request_by_receipt_number(http, mpesa):
    mpesa.transaction_status("NEF61H8J60")
    call = http.post.call_args.kwargs
    assert call["url"] == "https://daraja.test/mpesa/transactionstatus/v1/query"
    assert call["headers"]["Authorization"] == "Bearer token-1"
    assert call["json"] == {
        "Initiator": "testapiuser",
        "SecurityCredential": "credential",
        "CommandID": "TransactionStatusQuery",
        "TransactionID": "NEF61H8J60",
        "PartyA": "174379",
        "IdentifierType": "4",
        "ResultURL": "https://app.test/result",
        "QueueTimeOutURL": "https://app.test/timeout",
        "Remarks": "OK",
    }


def test_request_by_conversation_id(http, mpesa):
    mpesa.transaction_status(
        original_conversation_id="7071-4170", remarks="Late", occasion="Order 1"
    )
    payload = http.post.call_args.kwargs["json"]
    assert payload["OriginalConversationID"] == "7071-4170"
    assert payload["Remarks"] == "Late"
    assert payload["Occasion"] == "Order 1"
    assert "TransactionID" not in payload


def test_response_fields(mpesa):
    response = mpesa.transaction_status("NEF61H8J60")
    assert isinstance(response, InitiatorResponse)
    assert response.originator_conversation_id == "1236-7134259-1"
    assert response.conversation_id == "AG_20210709_1234409f86436c583e3f"
    assert response.response_code == "0"
    assert response.response_description == ACCEPTED["ResponseDescription"]
    assert response.json() == ACCEPTED


@pytest.mark.parametrize("ids", [{}, {"transaction_id": ""}])
def test_an_id_is_required(http, mpesa, ids):
    with pytest.raises(DarajaError, match="transaction_id"):
        mpesa.transaction_status(**ids)
    http.post.assert_not_called()


@pytest.mark.parametrize("name", ["remarks", "occasion"])
def test_comments_are_limited_to_100_characters(http, mpesa, name):
    mpesa.transaction_status("NEF61H8J60", **{name: "x" * 100})
    with pytest.raises(DarajaError, match=name):
        mpesa.transaction_status("NEF61H8J60", **{name: "x" * 101})
    assert http.post.call_count == 1


@pytest.mark.parametrize("name", INITIATOR)
def test_missing_setting_is_named(http, name):
    mpesa = MpesaPaymentGateway(**CONFIG, **{**INITIATOR, name: None})
    with pytest.raises(MissingSettingError, match=name):
        mpesa.transaction_status("NEF61H8J60")
    http.post.assert_not_called()


def test_stk_push_settings_are_not_needed(http):
    http.post.return_value = make_response(body=ACCEPTED)
    settings = ("api_host", "consumer_key", "consumer_secret", "business_shortcode")
    config = {name: CONFIG[name] for name in settings}
    mpesa = MpesaPaymentGateway(**config, **INITIATOR)
    assert mpesa.transaction_status("NEF61H8J60").response_code == "0"


def test_server_errors_are_retried(http, mpesa):
    http.post.side_effect = [make_response(503, "busy"), make_response(body=ACCEPTED)]
    assert mpesa.transaction_status("NEF61H8J60").response_code == "0"


def test_rejected_token_is_replaced(http, mpesa):
    rejected = {"errorCode": "400.003.01", "errorMessage": "Invalid Access Token"}
    http.get.return_value = token("token-2")
    http.post.side_effect = [make_response(400, rejected), make_response(body=ACCEPTED)]
    mpesa.transaction_status("NEF61H8J60")
    headers = http.post.call_args.kwargs["headers"]
    assert headers["Authorization"] == "Bearer token-2"


def test_a_completed_lookup_can_be_for_a_failed_payment():
    items = [
        {"Key": "TransactionReason"},
        {"Key": "TransactionStatus", "Value": "Declined"},
        {"Key": "ReceiptNo", "Value": "MBN31H462N"},
    ]
    result = parse_result(
        {
            "Result": {
                "OriginatorConversationID": "1236-7134259-1",
                "ResultCode": 0,
                "ResultParameters": {"ResultParameter": items},
                "ReferenceData": {"ReferenceItem": {"Key": "Occasion"}},
            }
        }
    )
    assert result.succeeded
    assert result.originator_conversation_id == "1236-7134259-1"
    assert result.parameters["TransactionStatus"] == "Declined"
