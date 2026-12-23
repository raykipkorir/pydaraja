"""Account balance tests. The samples are from Daraja's documentation."""

from decimal import Decimal

import pytest

from pydaraja import MpesaPaymentGateway
from pydaraja.exceptions import DarajaError, MissingSettingError
from pydaraja.results import (
    AccountBalance,
    InitiatorResponse,
    parse_account_balance,
    parse_result,
)

from .conftest import CONFIG, INITIATOR, make_response

ACCEPTED = {
    "OriginatorConversationID": "515-5258779-3",
    "ConversationID": "AG_20200123_0000417fed8ed666e976",
    "ResponseCode": "0",
    "ResponseDescription": "Accept the service request successfully",
}
BALANCES = (
    "Working Account|KES|700000.00|700000.00|0.00|0.00"
    "&Float Account|KES|0.00|0.00|0.00|0.00"
    "&Utility Account|KES|228037.00|228037.00|0.00|0.00"
    "&Charges Paid Account|KES|-1540.00|-1540.00|0.00|0.00"
    "&Organization Settlement Account|KES|0.00|0.00|0.00|0.00"
)


@pytest.fixture
def mpesa(http):
    http.post.return_value = make_response(body=ACCEPTED)
    return MpesaPaymentGateway(**CONFIG, **INITIATOR)


def test_request(http, mpesa):
    response = mpesa.account_balance()
    call = http.post.call_args.kwargs
    assert call["url"] == "https://daraja.test/mpesa/accountbalance/v1/query"
    assert call["json"] == {
        "Initiator": "testapiuser",
        "SecurityCredential": "credential",
        "CommandID": "AccountBalance",
        "PartyA": "174379",
        "IdentifierType": "4",
        "Remarks": "OK",
        "QueueTimeOutURL": "https://app.test/timeout",
        "ResultURL": "https://app.test/result",
    }
    assert isinstance(response, InitiatorResponse)
    assert response.originator_conversation_id == "515-5258779-3"


def test_remarks(http, mpesa):
    mpesa.account_balance(remarks="Payday")
    assert http.post.call_args.kwargs["json"]["Remarks"] == "Payday"
    with pytest.raises(DarajaError, match="remarks"):
        mpesa.account_balance(remarks="x" * 101)
    assert http.post.call_count == 1


def test_initiator_settings_are_required(http):
    with pytest.raises(MissingSettingError, match="initiator_name"):
        MpesaPaymentGateway(**CONFIG).account_balance()
    http.post.assert_not_called()


def test_balances_from_a_result():
    parameters = [
        {"Key": "AccountBalance", "Value": BALANCES},
        {"Key": "BOCompletedTime", "Value": "20200109125710"},
    ]
    result = parse_result(
        {
            "Result": {
                "ResultCode": "0",
                "ResultParameters": {"ResultParameter": parameters},
            }
        }
    )
    balances = parse_account_balance(result.parameters["AccountBalance"])
    assert list(balances) == [
        "Working Account",
        "Float Account",
        "Utility Account",
        "Charges Paid Account",
        "Organization Settlement Account",
    ]
    assert balances["Utility Account"].available == Decimal("228037.00")
    assert balances["Charges Paid Account"].current == Decimal("-1540.00")


def test_order_of_amounts():
    # a sample where they differ: available and reserved add up to current
    value = "Working Account|KES|346568.83|6186.83|340382.00|0.00"
    balance = parse_account_balance(value)["Working Account"]
    assert balance == AccountBalance(
        name="Working Account",
        currency="KES",
        current=Decimal("346568.83"),
        available=Decimal("6186.83"),
        reserved=Decimal("340382.00"),
        uncleared=Decimal("0.00"),
    )
    assert balance.available + balance.reserved == balance.current


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "Working Account",
        "Working Account|KES|1.00|1.00|0.00",
        "Working Account|KES|1.00|1.00|0.00|0.00|0.00",
        "Working Account|KES|1.00|abc|0.00|0.00",
    ],
)
def test_malformed_balance_raises(value):
    with pytest.raises(DarajaError, match="account balance"):
        parse_account_balance(value)
