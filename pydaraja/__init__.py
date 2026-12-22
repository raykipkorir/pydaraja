"""This module contains daraja API services"""

import base64
import logging
import time
from datetime import datetime

import requests
from requests import ConnectionError, Response

from .constants import TOKEN_EXPIRY_MARGIN_SECONDS, TransactionType
from .exceptions import InvalidUrlError
from .utils import (
    _format_phone_number,
    _handle_access_token_response_errors,
    _handle_common_response_errors,
    _validate_account_reference,
    _validate_amount,
    _validate_phone_number,
    authorize,
    retry_policy,
)

logging.basicConfig()
LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.DEBUG)


class MpesaPaymentGateway:
    """Mpesa payment gateway."""

    def __init__(
        self,
        consumer_key: str,
        consumer_secret: str,
        business_shortcode: str,
        passkey: str,
        api_host: str,
        callback_url: str,
        account_reference: str,
        transaction_type: TransactionType | str = TransactionType.PAYBILL,
        till_number: str | None = None,
    ) -> None:
        """Create a gateway.

        :param transaction_type: PAYBILL (default) or BUY_GOODS for till numbers
        :param till_number: Till that receives Buy Goods payments. Required for
            BUY_GOODS, where business_shortcode is the store/head office number
        """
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
        self._access_token_url = (
            f"{self.api_host}/oauth/v1/generate?grant_type=client_credentials"
        )
        self._stk_push_url = f"{self.api_host}/mpesa/stkpush/v1/processrequest"
        self._query_stk_push_url = f"{self.api_host}/mpesa/stkpushquery/v1/query"  # noqa: E501
        self._access_token_expiration_time = 0.0
        self._access_token = self._get_access_token()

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

    def _send_request(self, *args, **kwargs) -> Response:
        return requests.post(*args, **kwargs, timeout=30)

    @authorize
    def _make_request(self, *args, retry: bool = True, **kwargs) -> Response:
        """Send an authorized request and raise if it fails.

        :param retry: Resend on server errors. Turn off for requests that must not
            happen twice, since a failed one may still have been processed
        """
        kwargs["headers"] = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._access_token}",
        }
        LOGGER.info(f"Mpesa API request: {kwargs['url']}")
        send = retry_policy()(self._send_request) if retry else self._send_request
        response = send(*args, **kwargs)
        _handle_common_response_errors(response)
        return response

    def _generate_password(self, timestamp: str) -> str:
        """Generates api password using the shortcode, passkey and timestamp.

        The same timestamp must be sent in the request payload.
        """
        password_str = str(self.business_shortcode) + self.passkey + timestamp
        password_bytes = password_str.encode("ascii")
        return base64.b64encode(password_bytes).decode("utf-8")

    def trigger_stk_push(
        self,
        phone_number: str,
        amount: int,
        transaction_description: str | None = None,
        account_reference: str | None = None,
    ):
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
        return self._make_request(
            url=self._stk_push_url, headers=headers, json=payload, retry=False
        )

    def query_stk_push(self, checkout_request_id: str):
        """
        Query the status of stk push prompt payment.

        :param checkout_request_id: Acquired from the result of successful STK push payment # noqa: E501
        """
        headers = {}
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        payload = {
            "BusinessShortCode": self.business_shortcode,
            "Password": self._generate_password(timestamp),
            "Timestamp": timestamp,
            "CheckoutRequestID": checkout_request_id,
        }
        return self._make_request(
            url=self._query_stk_push_url, headers=headers, json=payload
        )
