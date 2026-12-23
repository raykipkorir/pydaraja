"""Payments that customers make directly to a PayBill or till (C2B)."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .constants import C2bRejection
from .exceptions import DarajaError


@dataclass(frozen=True)
class C2bPayment:
    """A payment that Daraja posted to your validation or confirmation URL.

    Details that Daraja left empty are None.
    """

    transaction_id: str
    amount: Decimal
    business_shortcode: str
    transaction_type: str | None = None
    transaction_time: str | None = None
    account_reference: str | None = None
    invoice_number: str | None = None
    account_balance: Decimal | None = None
    third_party_transaction_id: str | None = None
    phone_number: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    last_name: str | None = None


def parse_c2b_payment(payload: dict) -> C2bPayment:
    """Parse the JSON body that Daraja posts to your validation or confirmation URL.

    :raises DarajaError: If the payload is not a C2B payment
    """

    def text(name: str) -> str | None:
        value = payload.get(name)
        return None if value in (None, "") else str(value)

    try:
        balance = text("OrgAccountBalance")
        return C2bPayment(
            transaction_id=str(payload["TransID"]),
            amount=Decimal(str(payload["TransAmount"])),
            business_shortcode=str(payload["BusinessShortCode"]),
            transaction_type=text("TransactionType"),
            transaction_time=text("TransTime"),
            account_reference=text("BillRefNumber"),
            invoice_number=text("InvoiceNumber"),
            account_balance=None if balance is None else Decimal(balance),
            third_party_transaction_id=text("ThirdPartyTransID"),
            phone_number=text("MSISDN"),
            first_name=text("FirstName"),
            middle_name=text("MiddleName"),
            last_name=text("LastName"),
        )
    except (KeyError, TypeError, AttributeError, InvalidOperation) as error:
        raise DarajaError("Not a valid Daraja C2B payment.") from error


def accept_c2b_payment(third_party_transaction_id: str | None = None) -> dict:
    """Build the JSON reply that accepts a payment at your validation URL.

    :param third_party_transaction_id: Your own ID for the payment, which Daraja
        sends back with the confirmation
    """
    reply = {"ResultCode": "0", "ResultDesc": "Accepted"}
    if third_party_transaction_id:
        reply["ThirdPartyTransID"] = third_party_transaction_id
    return reply


def reject_c2b_payment(reason: C2bRejection = C2bRejection.OTHER) -> dict:
    """Build the JSON reply that rejects a payment at your validation URL.

    :param reason: Decides the message that the customer gets
    """
    return {"ResultCode": reason.value, "ResultDesc": "Rejected"}
