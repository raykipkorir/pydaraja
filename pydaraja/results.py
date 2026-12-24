"""Daraja's responses and results as objects."""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from requests import Response

from .exceptions import DarajaError
from .utils import _response_data


class _DarajaResponse(Response):
    """Fields that every response has.

    Still a requests.Response, so json() and status_code work as usual.
    """

    def __init__(self, response: Response) -> None:
        super().__init__()
        self.__dict__.update(response.__dict__)

    def _optional(self, name: str) -> str | None:
        value = _response_data(self).get(name)
        return None if value is None else str(value)

    def _required(self, name: str) -> str:
        value = self._optional(name)
        if value is None:
            raise DarajaError(
                f"Daraja's response has no {name}.", status_code=self.status_code
            )
        return value

    @property
    def response_code(self) -> str | None:
        """Whether Daraja accepted the request: "0" if it did."""
        return self._optional("ResponseCode")

    @property
    def response_description(self) -> str | None:
        return self._optional("ResponseDescription")


class _StkResponse(_DarajaResponse):
    """Fields that STK push and its status query share."""

    @property
    def checkout_request_id(self) -> str:
        """Identifies the payment in callbacks and status queries.

        :raises DarajaError: If Daraja didn't send one
        """
        return self._required("CheckoutRequestID")

    @property
    def merchant_request_id(self) -> str | None:
        return self._optional("MerchantRequestID")


class StkPushResponse(_StkResponse):
    """Daraja's reply to an STK push. It doesn't say whether the customer paid."""

    @property
    def customer_message(self) -> str | None:
        return self._optional("CustomerMessage")


class StkPushStatus(_StkResponse):
    """Daraja's reply to an STK push status query."""

    @property
    def result_code(self) -> str:
        """Outcome of the payment, e.g. "0" for paid or "1032" for cancelled.

        :raises DarajaError: If Daraja didn't send one
        """
        return self._required("ResultCode")

    @property
    def result_description(self) -> str | None:
        return self._optional("ResultDesc")

    @property
    def succeeded(self) -> bool:
        """Whether the customer paid.

        :raises DarajaError: If Daraja didn't send a result code
        """
        return self.result_code == "0"


class InitiatorResponse(_DarajaResponse):
    """Daraja's reply to a request whose result it posts to your result URL later."""

    @property
    def originator_conversation_id(self) -> str:
        """Identifies the request. The result has the same ID.

        :raises DarajaError: If Daraja didn't send one
        """
        return self._required("OriginatorConversationID")

    @property
    def conversation_id(self) -> str | None:
        return self._optional("ConversationID")


class C2bResponse(_DarajaResponse):
    """Daraja's reply to registering C2B URLs or simulating a payment."""

    @property
    def originator_conversation_id(self) -> str | None:
        # Daraja misspells this field in C2B responses
        return self._optional("OriginatorCoversationID") or self._optional(
            "OriginatorConversationID"
        )


@dataclass(frozen=True)
class DarajaResult:
    """Outcome of a request that Daraja processes in the background.

    A name that Daraja sends more than once in parameters has a list of its values.
    """

    result_code: str
    result_description: str | None = None
    conversation_id: str | None = None
    originator_conversation_id: str | None = None
    transaction_id: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    reference_data: dict[str, Any] = field(default_factory=dict)

    @property
    def succeeded(self) -> bool:
        """Whether Daraja processed the request successfully."""
        return self.result_code == "0"


def _key_values(container: Any, name: str, key: str = "Key") -> dict[str, Any]:
    """Flatten Daraja's Key/Value items, which can be a list or a single item.

    :param key: Field that names each item, which is "Name" in STK push callbacks
    """
    items = container.get(name) if isinstance(container, dict) else None
    if isinstance(items, dict):
        items = [items]
    grouped: dict[str, list] = {}
    for item in items or []:
        # Daraja leaves out Value when it is empty
        grouped.setdefault(item[key], []).append(item.get("Value"))
    return {
        item_name: values[0] if len(values) == 1 else values
        for item_name, values in grouped.items()
    }


def parse_result(payload: dict) -> DarajaResult:
    """Parse the JSON body that Daraja posts to your result URL.

    :raises DarajaError: If the payload is not a Daraja result
    """
    try:
        result = payload["Result"]
        return DarajaResult(
            # sent as a number by some APIs and as text by others
            result_code=str(result["ResultCode"]),
            result_description=result.get("ResultDesc"),
            conversation_id=result.get("ConversationID"),
            originator_conversation_id=result.get("OriginatorConversationID"),
            transaction_id=result.get("TransactionID"),
            parameters=_key_values(result.get("ResultParameters"), "ResultParameter"),
            reference_data=_key_values(result.get("ReferenceData"), "ReferenceItem"),
        )
    except (KeyError, TypeError, AttributeError) as error:
        raise DarajaError("Not a valid Daraja result.") from error


@dataclass(frozen=True)
class StkCallback:
    """Outcome of an STK push that Daraja posted to your callback URL.

    The payment details are None if the customer didn't pay.
    """

    checkout_request_id: str
    result_code: str
    merchant_request_id: str | None = None
    result_description: str | None = None
    amount: Decimal | None = None
    receipt_number: str | None = None
    transaction_date: str | None = None
    phone_number: str | None = None

    @property
    def succeeded(self) -> bool:
        """Whether the customer paid."""
        return self.result_code == "0"


def parse_stk_callback(payload: dict) -> StkCallback:
    """Parse the JSON body that Daraja posts to your callback URL after an STK push.

    :raises DarajaError: If the payload is not an STK push callback
    """
    try:
        callback = payload["Body"]["stkCallback"]
        # Daraja leaves out CallbackMetadata when the customer didn't pay
        details = _key_values(callback.get("CallbackMetadata"), "Item", key="Name")

        def text(name: str) -> str | None:
            value = details.get(name)
            return None if value in (None, "") else str(value)

        amount = text("Amount")
        return StkCallback(
            checkout_request_id=str(callback["CheckoutRequestID"]),
            result_code=str(callback["ResultCode"]),
            merchant_request_id=callback.get("MerchantRequestID"),
            result_description=callback.get("ResultDesc"),
            amount=None if amount is None else Decimal(amount),
            receipt_number=text("MpesaReceiptNumber"),
            transaction_date=text("TransactionDate"),
            phone_number=text("PhoneNumber"),
        )
    except (KeyError, TypeError, AttributeError, InvalidOperation) as error:
        raise DarajaError("Not a valid Daraja STK push callback.") from error


@dataclass(frozen=True)
class AccountBalance:
    """Balance of one of the business's M-PESA accounts."""

    name: str
    currency: str
    current: Decimal
    available: Decimal
    reserved: Decimal
    uncleared: Decimal


def parse_account_balance(value: str) -> dict[str, AccountBalance]:
    """Parse the AccountBalance parameter of an account balance result.

    :param value: Accounts separated by &, each with fields separated by |
    :return: Balances by account name, e.g. "Utility Account"
    :raises DarajaError: If the value is not in Daraja's format
    """
    balances = {}
    try:
        for account in value.split("&"):
            name, currency, *amounts = account.split("|")
            current, available, reserved, uncleared = map(Decimal, amounts)
            balances[name] = AccountBalance(
                name, currency, current, available, reserved, uncleared
            )
    except (AttributeError, ValueError, InvalidOperation) as error:
        raise DarajaError("Not a valid Daraja account balance.") from error
    return balances
