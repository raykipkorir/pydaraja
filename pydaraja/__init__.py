"""This module contains daraja API services"""

import base64
import logging
import threading
import time
import uuid
from datetime import datetime

import requests
from requests import ConnectionError, Response

from .constants import (
    C2B_RESPONSE_TYPES,
    SHORTCODE_IDENTIFIER_TYPE,
    TOKEN_EXPIRY_MARGIN_SECONDS,
    B2cPaymentType,
    TransactionType,
)
from .exceptions import (
    DarajaError,
    InvalidUrlError,
    MissingSettingError,
    PaymentOutcomeUnknownError,
)
from .results import C2bResponse, InitiatorResponse, StkPushResponse, StkPushStatus
from .utils import (
    _access_token_rejected,
    _format_phone_number,
    _handle_access_token_response_errors,
    _handle_common_response_errors,
    _validate_account_reference,
    _validate_amount,
    _validate_comment,
    _validate_phone_number,
    authorize,
    retry_policy,
)

logging.basicConfig()
LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.DEBUG)


def _missing_setting_error(*names: str) -> MissingSettingError:
    return MissingSettingError(
        f"Create the gateway with {', '.join(names)} to make this call."
    )


class MpesaPaymentGateway:
    """Mpesa payment gateway."""

    def __init__(
        self,
        consumer_key: str,
        consumer_secret: str,
        business_shortcode: str,
        passkey: str | None = None,
        api_host: str | None = None,
        callback_url: str | None = None,
        account_reference: str | None = None,
        transaction_type: TransactionType | str = TransactionType.PAYBILL,
        till_number: str | None = None,
        initiator_name: str | None = None,
        security_credential: str | None = None,
        result_url: str | None = None,
        queue_timeout_url: str | None = None,
    ) -> None:
        """Create a gateway.

        Settings that a call needs but the gateway doesn't have raise
        MissingSettingError when you make the call.

        :param api_host: Daraja sandbox or production host. Always required
        :param passkey: Needed for STK push and its status query
        :param callback_url: Needed for STK push
        :param account_reference: Default reference for STK push
        :param transaction_type: PAYBILL (default) or BUY_GOODS for till numbers
        :param till_number: Till that receives Buy Goods payments. Required for
            BUY_GOODS, where business_shortcode is the store/head office number
        :param initiator_name: API user for transaction status, account balance and B2C
        :param security_credential: The initiator's encrypted password
        :param result_url: Where Daraja posts the initiator requests' results
        :param queue_timeout_url: Where Daraja reports initiator requests that time out
        """
        if not api_host:
            raise ValueError("api_host is required.")
        self.transaction_type = TransactionType(transaction_type)
        if self.transaction_type is TransactionType.BUY_GOODS and not till_number:
            raise ValueError("till_number is required for Buy Goods payments.")
        if self.transaction_type is TransactionType.PAYBILL and till_number:
            raise ValueError("till_number is only used for Buy Goods payments.")
        self.till_number = till_number
        self.api_host = api_host
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self.business_shortcode = business_shortcode
        self.passkey = passkey
        self.callback_url = callback_url
        self.account_reference = account_reference
        self.initiator_name = initiator_name
        self.security_credential = security_credential
        self.result_url = result_url
        self.queue_timeout_url = queue_timeout_url
        self._access_token_url = (
            f"{self.api_host}/oauth/v1/generate?grant_type=client_credentials"
        )
        self._stk_push_url = f"{self.api_host}/mpesa/stkpush/v1/processrequest"
        self._query_stk_push_url = f"{self.api_host}/mpesa/stkpushquery/v1/query"  # noqa: E501
        self._transaction_status_url = (
            f"{self.api_host}/mpesa/transactionstatus/v1/query"
        )
        self._account_balance_url = f"{self.api_host}/mpesa/accountbalance/v1/query"
        self._c2b_register_url = f"{self.api_host}/mpesa/c2b/v2/registerurl"
        self._c2b_simulate_url = f"{self.api_host}/mpesa/c2b/v2/simulate"
        self._b2c_payment_url = f"{self.api_host}/mpesa/b2c/v3/paymentrequest"
        self._access_token_expiration_time = 0.0
        self._access_token_lock = threading.Lock()
        self._access_token = self._get_access_token()

    def __getstate__(self) -> dict:
        # locks can't be pickled, and apps may keep gateways in a cache
        state = self.__dict__.copy()
        del state["_access_token_lock"]
        return state

    def __setstate__(self, state: dict) -> None:
        self.__dict__.update(state)
        self._access_token_lock = threading.Lock()

    @retry_policy()
    def _request_access_token(self) -> Response:
        return requests.get(
            self._access_token_url,
            auth=(self.consumer_key, self.consumer_secret),
            timeout=30,
        )

    def _get_access_token(self) -> str:
        """Generate an OAuth access token."""
        LOGGER.info(f"Mpesa API Token request: {self._access_token_url}")
        try:
            response = self._request_access_token()
        except ConnectionError:
            msg = "Provide a valid Daraja API endpoint."
            raise InvalidUrlError(msg)
        return _handle_access_token_response_errors(self, response)

    def _access_token_expired(self) -> bool:
        """Check whether the token has expired or is about to."""
        return (
            time.time()
            >= self._access_token_expiration_time - TOKEN_EXPIRY_MARGIN_SECONDS
        )

    def _renew_access_token(self, old_token: str) -> None:
        """Replace old_token, unless another thread has already done it.

        Daraja's docs say a new token cancels the previous one, so threads must not
        each request their own.
        """
        with self._access_token_lock:
            if self._access_token == old_token:
                self._access_token = self._get_access_token()

    def _require_settings(self, *names: str) -> None:
        missing = [name for name in names if not getattr(self, name)]
        if missing:
            raise _missing_setting_error(*missing)

    def _require_initiator_settings(self) -> None:
        self._require_settings(
            "initiator_name", "security_credential", "result_url", "queue_timeout_url"
        )

    def _send_request(self, *args, **kwargs) -> Response:
        return requests.post(*args, **kwargs, timeout=30)

    @authorize
    def _make_request(self, *args, retry: bool = True, **kwargs) -> Response:
        """Send an authorized request and raise if it fails.

        :param retry: Resend on server errors. Turn off for requests that must not
            happen twice, since a failed one may still have been processed
        """
        LOGGER.info(f"Mpesa API request: {kwargs['url']}")
        send = retry_policy()(self._send_request) if retry else self._send_request

        def send_with_token(token: str) -> Response:
            kwargs["headers"] = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            }
            return send(*args, **kwargs)

        token = self._access_token
        response = send_with_token(token)
        if _access_token_rejected(response):
            # Daraja didn't process the request, so it's safe to send it again
            LOGGER.info("Access token was rejected. Getting a new one.")
            self._renew_access_token(token)
            response = send_with_token(self._access_token)
        _handle_common_response_errors(response)
        return response

    def _generate_password(self, timestamp: str) -> str:
        """Generates api password using the shortcode, passkey and timestamp.

        The same timestamp must be sent in the request payload.
        """
        password_str = f"{self.business_shortcode}{self.passkey}{timestamp}"
        password_bytes = password_str.encode("ascii")
        return base64.b64encode(password_bytes).decode("utf-8")

    def _make_initiator_request(
        self, url: str, command_id: str, remarks: str, extra: dict | None = None
    ) -> InitiatorResponse:
        """Send a query on behalf of the initiator, about the gateway's shortcode."""
        _validate_comment("remarks", remarks)
        self._require_initiator_settings()
        payload = {
            "Initiator": self.initiator_name,
            "SecurityCredential": self.security_credential,
            "CommandID": command_id,
            "PartyA": self.business_shortcode,
            "IdentifierType": SHORTCODE_IDENTIFIER_TYPE,
            "ResultURL": self.result_url,
            "QueueTimeOutURL": self.queue_timeout_url,
            "Remarks": remarks,
            **(extra or {}),
        }
        return InitiatorResponse(self._make_request(url=url, json=payload))

    def trigger_stk_push(
        self,
        phone_number: str,
        amount: int,
        transaction_description: str | None = None,
        account_reference: str | None = None,
    ) -> StkPushResponse:
        """Initiate a stk push prompt payment.

        :param phone_number: Provide valid phone number
        :param amount: Amount to be sent. Must be greater than 0
        :param transaction_description: Short description of the payment
        :param account_reference: What this payment is for, e.g. an order number.
            At most 12 characters. Defaults to the gateway's account_reference
        """
        _validate_phone_number(phone_number)
        phone_number = _format_phone_number(phone_number)
        _validate_amount(amount)
        if account_reference is None:
            account_reference = self.account_reference
        if account_reference is None:
            raise _missing_setting_error("account_reference")
        self._require_settings("passkey", "callback_url")
        _validate_account_reference(account_reference)
        if transaction_description is None:
            transaction_description = (
                f"Business shortcode {self.business_shortcode} transaction"
            )
        headers = {}
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        payload = {
            "BusinessShortCode": self.business_shortcode,
            "Password": self._generate_password(timestamp),
            "Timestamp": timestamp,
            "TransactionType": self.transaction_type.value,
            "Amount": amount,
            "PartyA": phone_number,
            "PartyB": self.till_number or self.business_shortcode,
            "PhoneNumber": phone_number,
            "CallBackURL": self.callback_url,
            "AccountReference": account_reference,
            "TransactionDesc": transaction_description,
        }
        # a resend could prompt the customer twice
        response = self._make_request(
            url=self._stk_push_url, headers=headers, json=payload, retry=False
        )
        return StkPushResponse(response)

    def query_stk_push(self, checkout_request_id: str) -> StkPushStatus:
        """
        Query the status of stk push prompt payment.

        :param checkout_request_id: Acquired from the result of successful STK push payment # noqa: E501
        """
        self._require_settings("passkey")
        headers = {}
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        payload = {
            "BusinessShortCode": self.business_shortcode,
            "Password": self._generate_password(timestamp),
            "Timestamp": timestamp,
            "CheckoutRequestID": checkout_request_id,
        }
        response = self._make_request(
            url=self._query_stk_push_url, headers=headers, json=payload
        )
        return StkPushStatus(response)

    def transaction_status(
        self,
        transaction_id: str | None = None,
        original_conversation_id: str | None = None,
        remarks: str = "OK",
        occasion: str | None = None,
    ) -> InitiatorResponse:
        """Ask what happened to an M-PESA transaction.

        Daraja posts the answer to the gateway's result_url. Read it with
        pydaraja.results.parse_result. Pass at least one of the two IDs.

        :param transaction_id: M-PESA receipt number
        :param original_conversation_id: Originator conversation ID of the request
            that made the transaction, for when there is no receipt number
        :param remarks: Comment sent with the request. At most 100 characters
        :param occasion: Optional extra comment. At most 100 characters
        """
        if not transaction_id and not original_conversation_id:
            raise DarajaError("Provide transaction_id or original_conversation_id.")
        _validate_comment("occasion", occasion or "")
        optional = {
            "TransactionID": transaction_id,
            "OriginalConversationID": original_conversation_id,
            "Occasion": occasion,
        }
        return self._make_initiator_request(
            self._transaction_status_url,
            "TransactionStatusQuery",
            remarks,
            {name: value for name, value in optional.items() if value},
        )

    def account_balance(self, remarks: str = "OK") -> InitiatorResponse:
        """Ask for the balances of the business's own M-PESA accounts.

        Daraja posts the answer to the gateway's result_url. Read it with
        pydaraja.results.parse_result and parse_account_balance.

        :param remarks: Comment sent with the request. At most 100 characters
        """
        return self._make_initiator_request(
            self._account_balance_url, "AccountBalance", remarks
        )

    def register_c2b_urls(
        self,
        confirmation_url: str,
        validation_url: str,
        response_type: str = "Completed",
    ) -> C2bResponse:
        """Tell Daraja where to post payments made directly to the shortcode.

        In production this works once. To change the URLs, delete them on the Daraja
        portal first.

        :param confirmation_url: Receives every completed payment
        :param validation_url: Asked to accept or reject each payment first, if
            Safaricom has turned on external validation for the shortcode
        :param response_type: What M-PESA does with a payment if validation_url
            doesn't answer in time: "Completed" or "Cancelled"
        """
        if response_type not in C2B_RESPONSE_TYPES:
            raise DarajaError(
                f"response_type must be {' or '.join(C2B_RESPONSE_TYPES)}."
            )
        payload = {
            "ShortCode": self.business_shortcode,
            "ResponseType": response_type,
            "ConfirmationURL": confirmation_url,
            "ValidationURL": validation_url,
        }
        return C2bResponse(self._make_request(url=self._c2b_register_url, json=payload))

    def simulate_c2b(
        self, phone_number: str, amount: int, account_reference: str | None = None
    ) -> C2bResponse:
        """Simulate a customer paying the shortcode directly. Sandbox only.

        :param phone_number: Daraja's test number, 254708374149
        :param amount: Amount to pay. Must be greater than 0
        :param account_reference: Account number that the customer enters. Defaults to
            the gateway's account_reference. Not used for Buy Goods
        """
        _validate_phone_number(phone_number)
        _validate_amount(amount)
        if self.transaction_type is TransactionType.BUY_GOODS:
            account_reference = None
        else:
            account_reference = account_reference or self.account_reference
            if not account_reference:
                raise _missing_setting_error("account_reference")
        payload = {
            "ShortCode": int(self.till_number or self.business_shortcode),
            "CommandID": self.transaction_type.value,
            "Amount": amount,
            "Msisdn": int(_format_phone_number(phone_number)),
            "BillRefNumber": account_reference,
        }
        # a resend could simulate the payment twice
        return C2bResponse(
            self._make_request(url=self._c2b_simulate_url, json=payload, retry=False)
        )

    def send_b2c_payment(
        self,
        phone_number: str,
        amount: int,
        originator_conversation_id: str | None = None,
        payment_type: B2cPaymentType = B2cPaymentType.BUSINESS,
        remarks: str = "OK",
        occasion: str | None = None,
    ) -> InitiatorResponse:
        """Send money from the business to a customer.

        Daraja posts the outcome to the gateway's result_url. Read it with
        pydaraja.results.parse_result.

        :param phone_number: Who to pay
        :param amount: Amount to send, as a whole number
        :param originator_conversation_id: Your own unique ID for this payment. Save it
            before calling this, so that you can check the payment if anything goes
            wrong. Daraja rejects an ID that it has seen before, so resending with the
            same ID can't pay twice. Generated if you leave it out
        :param payment_type: What the payment is for
        :param remarks: Comment sent with the payment. 2 to 100 characters
        :param occasion: Optional extra comment. At most 100 characters
        :raises PaymentOutcomeUnknownError: If the payment may have been made. Don't
            pay again with a new ID until you have checked
        """
        _validate_phone_number(phone_number)
        _validate_amount(amount)
        _validate_comment("remarks", remarks, min_length=2)
        _validate_comment("occasion", occasion or "")
        self._require_initiator_settings()
        if originator_conversation_id is None:
            originator_conversation_id = str(uuid.uuid4())
        elif not originator_conversation_id:
            raise DarajaError("originator_conversation_id can't be empty.")
        payload = {
            "OriginatorConversationID": originator_conversation_id,
            "InitiatorName": self.initiator_name,
            "SecurityCredential": self.security_credential,
            "CommandID": payment_type.value,
            "Amount": int(amount),
            "PartyA": self.business_shortcode,
            "PartyB": _format_phone_number(phone_number),
            "Remarks": remarks,
            "QueueTimeOutURL": self.queue_timeout_url,
            "ResultURL": self.result_url,
        }
        if occasion:
            # Daraja's spelling
            payload["Occassion"] = occasion

        # done first, so that failing to get a token isn't mistaken for a payment
        # that may have been made
        if self._access_token_expired():
            self._renew_access_token(self._access_token)

        def outcome_unknown(reason: object, **details) -> PaymentOutcomeUnknownError:
            return PaymentOutcomeUnknownError(
                f"Payment {originator_conversation_id} may have been made: {reason}",
                originator_conversation_id=originator_conversation_id,
                **details,
            )

        try:
            # a resend could pay the customer twice
            response = InitiatorResponse(
                self._make_request(url=self._b2c_payment_url, json=payload, retry=False)
            )
        except requests.RequestException as error:
            raise outcome_unknown(error) from error
        except DarajaError as error:
            if error.status_code is None or error.status_code < 500:
                raise
            raise outcome_unknown(
                error, status_code=error.status_code, error_code=error.error_code
            ) from error
        if response.response_code != "0":
            raise outcome_unknown(response.text, status_code=response.status_code)
        return response
