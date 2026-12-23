"""C2B tests. The samples are from Daraja's documentation."""

from decimal import Decimal

import pytest

from pydaraja import MpesaPaymentGateway
from pydaraja.c2b import (
    C2bPayment,
    accept_c2b_payment,
    parse_c2b_payment,
    reject_c2b_payment,
)
from pydaraja.constants import C2bRejection, TransactionType
from pydaraja.exceptions import (
    DarajaError,
    InvalidPaymentAmountError,
    InvalidPhoneNumberError,
    MissingSettingError,
)
from pydaraja.results import C2bResponse

from .conftest import CONFIG, make_response

REGISTERED = {
    "OriginatorCoversationID": "6e86-45dd-91ac-fd5d4178ab523408729",
    "ResponseCode": "0",
    "ResponseDescription": "Success",
}
PAYMENT = {
    "TransactionType": "Pay Bill",
    "TransID": "RKL51ZDR4F",
    "TransTime": "20231121121325",
    "TransAmount": "5.00",
    "BusinessShortCode": "600966",
    "BillRefNumber": "Sample Transaction",
    "InvoiceNumber": "",
    "OrgAccountBalance": "25.00",
    "ThirdPartyTransID": "",
    "MSISDN": "2547 ***** 126",
    "FirstName": "NICHOLAS",
    "MiddleName": "",
    "LastName": "",
}
URLS = ("https://app.test/confirmation", "https://app.test/validation")
SETTINGS = ("api_host", "consumer_key", "consumer_secret", "business_shortcode")
MINIMAL = {name: CONFIG[name] for name in SETTINGS}


@pytest.fixture
def mpesa(http):
    http.post.return_value = make_response(body=REGISTERED)
    return MpesaPaymentGateway(**MINIMAL)


def test_register_urls(http, mpesa):
    response = mpesa.register_c2b_urls(*URLS)
    call = http.post.call_args.kwargs
    assert call["url"] == "https://daraja.test/mpesa/c2b/v2/registerurl"
    assert call["json"] == {
        "ShortCode": "174379",
        "ResponseType": "Completed",
        "ConfirmationURL": "https://app.test/confirmation",
        "ValidationURL": "https://app.test/validation",
    }
    assert isinstance(response, C2bResponse)
    assert response.response_code == "0"
    assert response.originator_conversation_id == REGISTERED["OriginatorCoversationID"]


def test_correctly_spelled_conversation_id(http, mpesa):
    http.post.return_value = make_response(body={"OriginatorConversationID": "1-2"})
    assert mpesa.register_c2b_urls(*URLS).originator_conversation_id == "1-2"


def test_payments_can_be_cancelled_by_default(http, mpesa):
    mpesa.register_c2b_urls(*URLS, response_type="Cancelled")
    assert http.post.call_args.kwargs["json"]["ResponseType"] == "Cancelled"


@pytest.mark.parametrize("response_type", ["completed", "Canceled", "", None])
def test_response_type_must_be_spelled_as_daraja_expects(http, mpesa, response_type):
    with pytest.raises(DarajaError, match="Completed or Cancelled"):
        mpesa.register_c2b_urls(*URLS, response_type=response_type)
    http.post.assert_not_called()


def test_registering_again_in_production_raises_without_retrying(http, mpesa):
    error = {
        "errorCode": "500.003.1001",
        "errorMessage": "Urls are already registered.",
    }
    http.post.return_value = make_response(500, error)
    with pytest.raises(DarajaError, match="already registered"):
        mpesa.register_c2b_urls(*URLS)
    assert http.post.call_count == 1


def test_simulate_paybill_payment(http, mpesa):
    mpesa.simulate_c2b("0708374149", 1, account_reference="ORDER1042")
    call = http.post.call_args.kwargs
    assert call["url"] == "https://daraja.test/mpesa/c2b/v2/simulate"
    assert call["json"] == {
        "ShortCode": 174379,
        "CommandID": "CustomerPayBillOnline",
        "Amount": 1,
        "Msisdn": 254708374149,
        "BillRefNumber": "ORDER1042",
    }


def test_simulate_uses_the_gateways_account_reference(http):
    MpesaPaymentGateway(**CONFIG).simulate_c2b("0708374149", 1)
    assert http.post.call_args.kwargs["json"]["BillRefNumber"] == "SAF"


def test_simulate_till_payment(http):
    mpesa = MpesaPaymentGateway(
        **CONFIG, transaction_type=TransactionType.BUY_GOODS, till_number="555555"
    )
    mpesa.simulate_c2b("0708374149", 1)
    payload = http.post.call_args.kwargs["json"]
    assert payload["ShortCode"] == 555555
    assert payload["CommandID"] == "CustomerBuyGoodsOnline"
    assert payload["BillRefNumber"] is None


def test_simulate_checks_its_input(http, mpesa):
    with pytest.raises(InvalidPhoneNumberError):
        mpesa.simulate_c2b("123", 1, "A")
    with pytest.raises(InvalidPaymentAmountError):
        mpesa.simulate_c2b("0708374149", 0, "A")
    with pytest.raises(MissingSettingError, match="account_reference"):
        mpesa.simulate_c2b("0708374149", 1)
    http.post.assert_not_called()


def test_simulated_payment_is_never_resent(http, mpesa):
    http.post.return_value = make_response(503, "busy")
    with pytest.raises(DarajaError):
        mpesa.simulate_c2b("0708374149", 1, "A")
    assert http.post.call_count == 1


def test_parse_payment():
    assert parse_c2b_payment(PAYMENT) == C2bPayment(
        transaction_id="RKL51ZDR4F",
        amount=Decimal("5.00"),
        business_shortcode="600966",
        transaction_type="Pay Bill",
        transaction_time="20231121121325",
        account_reference="Sample Transaction",
        account_balance=Decimal("25.00"),
        phone_number="2547 ***** 126",
        first_name="NICHOLAS",
    )


def test_validation_request_has_no_balance():
    payment = parse_c2b_payment({**PAYMENT, "OrgAccountBalance": ""})
    assert payment.account_balance is None


def test_numbers_keep_their_exact_value():
    payment = parse_c2b_payment(
        {**PAYMENT, "TransAmount": 5.1, "BusinessShortCode": 600966}
    )
    assert payment.amount == Decimal("5.1")
    assert payment.business_shortcode == "600966"


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {**PAYMENT, "TransAmount": "abc"},
        {**PAYMENT, "OrgAccountBalance": "abc"},
        {name: value for name, value in PAYMENT.items() if name != "TransID"},
    ],
)
def test_invalid_payment_raises(payload):
    with pytest.raises(DarajaError, match="C2B payment"):
        parse_c2b_payment(payload)


def test_accept():
    assert accept_c2b_payment() == {"ResultCode": "0", "ResultDesc": "Accepted"}
    assert accept_c2b_payment("order-1")["ThirdPartyTransID"] == "order-1"


def test_reject():
    assert reject_c2b_payment() == {
        "ResultCode": "C2B00016",
        "ResultDesc": "Rejected",
    }
    reply = reject_c2b_payment(C2bRejection.INVALID_ACCOUNT_NUMBER)
    assert reply["ResultCode"] == "C2B00012"
