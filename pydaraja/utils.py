"""This module contains utility functions"""

import logging
import random
import re
import time
from functools import wraps

from requests import Response

from .constants import (
    CLIENT_ERROR_CODES,
    DUPLICATE_REQUEST_ERROR_CODE,
    IDEMPOTENCY_ERROR_CODES,
    INVALID_TOKEN_ERROR_CODES,
    MAX_ACCOUNT_REFERENCE_LENGTH,
    MAX_COMMENT_LENGTH,
    URLS_REGISTERED_MESSAGE,
    DarajaErrorMessages,
)
from .exceptions import (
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

logging.basicConfig()
LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.DEBUG)

RETRY_STATUS_CODES = (500, 502, 503, 504)


def authorize(func):
    """Renew the access token before the call if it has expired."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        self = args[0]
        # read before the check, so a renewal by another thread is noticed
        token = self._access_token
        if self._access_token_expired():
            self._renew_access_token(token)
        response = func(*args, **kwargs)
        return response

    return wrapper


def exponential_backoff_with_jitter(base_delay=1, max_delay=64, factor=2, jitter=0.1):
    """Exponential backoff retry policy."""
    delay = base_delay
    while True:
        yield delay + random.uniform(-jitter * delay, jitter * delay)
        delay = min(delay * factor, max_delay)


def _response_data(response: Response) -> dict:
    """Return the JSON body, or an empty dict if there isn't one.

    Gateway errors (502, 503, 504) often come back as HTML.
    """
    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _should_retry(response: Response) -> bool:
    if response.status_code not in RETRY_STATUS_CODES:
        return False
    data = _response_data(response)
    if data.get("errorCode") in (
        *IDEMPOTENCY_ERROR_CODES,
        DUPLICATE_REQUEST_ERROR_CODE,
    ):
        return False
    return URLS_REGISTERED_MESSAGE not in str(data.get("errorMessage")).lower()


def _access_token_rejected(response: Response) -> bool:
    return (
        response.status_code >= 400
        and _response_data(response).get("errorCode") in INVALID_TOKEN_ERROR_CODES
    )


def retry_policy(retries=5):
    """Retry server errors, returning the last response if they persist.

    The wrapped function must return the response rather than raise on an error
    status, otherwise there is nothing to retry on.
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            backoff = exponential_backoff_with_jitter()
            response = func(*args, **kwargs)
            for _ in range(retries - 1):
                if not _should_retry(response):
                    break
                delay = next(backoff)
                LOGGER.info(f"Retrying in {delay:.1f} seconds...")
                time.sleep(delay)
                response = func(*args, **kwargs)
            return response

        return wrapper

    return decorator


def _error_details(response: Response) -> dict:
    """Return what a DarajaError needs to know about the response."""
    return {
        "status_code": response.status_code,
        "error_code": _response_data(response).get("errorCode"),
    }


def _handle_common_response_errors(response: Response):
    """Handle response after Daraja api post request."""
    data = _response_data(response)
    details = _error_details(response)

    # handle payload errors when sending post requests.
    if (
        response.status_code == 400
        and data.get("errorMessage") == DarajaErrorMessages.INVALID_AMOUNT.value
    ):
        msg = "Invalid payment amount."
        raise InvalidPaymentAmountError(msg, **details)
    if (
        response.status_code == 400
        and data.get("errorMessage") == DarajaErrorMessages.INVALID_PHONE_NUMBER.value
    ):
        msg = "Invalid phone number."
        raise InvalidPhoneNumberError(msg, **details)
    if (
        response.status_code == 400
        and data.get("errorMessage") == DarajaErrorMessages.INVALID_CALLBACK_URL.value
    ):
        msg = "Invalid callback url."
        raise InvalidCallbackUrlError(msg, **details)

    # handle idempotency errors and any other error
    if response.status_code >= 400:
        LOGGER.debug(f"{data}, Status code: {response.status_code}")
        if (
            data.get("errorCode") in IDEMPOTENCY_ERROR_CODES
            and data.get("errorMessage")
            == DarajaErrorMessages.IDEMPOTENCY_ERROR_MSG.value
        ):
            msg = DarajaErrorMessages.IDEMPOTENCY_ERROR_MSG.value
            LOGGER.error(msg)
            raise IdempotencyError(msg, **details)
        if (
            data.get("errorCode") in CLIENT_ERROR_CODES
            and data.get("errorMessage") == DarajaErrorMessages.WRONG_CREDENTIALS.value
        ):
            LOGGER.error(DarajaErrorMessages.WRONG_CREDENTIALS.value)
            raise InvalidCredentialsError(
                "Invalid business shortcode or passkey.", **details
            )
        if (
            data.get("errorCode") in CLIENT_ERROR_CODES
            and data.get("errorMessage")
            == DarajaErrorMessages.INVALID_CHECKOUT_REQUEST_ID.value
        ):
            msg = DarajaErrorMessages.INVALID_CHECKOUT_REQUEST_ID.value
            LOGGER.error(msg)
            raise InvalidCheckoutRequestIdError(msg, **details)

        # catch unknown errors
        msg = f"{data or response.text}, Status code: {response.status_code}"
        LOGGER.error(msg)
        raise DarajaError(msg, **details)


def _handle_access_token_response_errors(instance, response: Response) -> str:
    """Handle response errors after token request."""
    details = _error_details(response)
    if response.status_code == 200:
        access_token = response.json()["access_token"]
        instance._access_token_expiration_time = (
            int(response.json()["expires_in"]) + time.time()
        )
        return access_token
    elif response.status_code == 400:
        msg = "Failed to get access token. Invalid consumer key or consumer secret."  # noqa: E501
        LOGGER.error(msg)
        raise ClientError(msg, **details)
    elif 400 <= response.status_code < 500:
        msg = "Invalid client credentials."
        raise ClientError(msg, **details)
    else:
        # server errors have already been retried by this point
        msg = f"Failed to get access token. Status code: {response.status_code}"
        LOGGER.error(msg)
        raise DarajaError(msg, **details)


def _validate_phone_number(phone_number: str) -> None:
    """Validate phone number."""
    pattern = r"^(?:254|\+254|0)?((?:(?:7(?:(?:[01249][0-9])|(?:5[789])|(?:6[89])))|(?:1(?:[1][0-5])))[0-9]{6})$"  # noqa: E501

    if re.match(pattern, phone_number) is None:
        raise InvalidPhoneNumberError("Invalid phone number")


def _format_phone_number(phone_number: str) -> str:
    """Format a valid phone number as 254 followed by 9 digits."""
    return "254" + phone_number[-9:]


def _validate_account_reference(account_reference: str) -> None:
    """Validate account reference."""
    if not 1 <= len(account_reference) <= MAX_ACCOUNT_REFERENCE_LENGTH:
        raise InvalidAccountReferenceError(
            f"Account reference must be 1 to {MAX_ACCOUNT_REFERENCE_LENGTH} characters"
        )


def _validate_comment(name: str, comment: str, min_length: int = 0) -> None:
    """Validate the remarks or occasion of an initiator request."""
    if len(comment) > MAX_COMMENT_LENGTH:
        raise DarajaError(f"{name} must be at most {MAX_COMMENT_LENGTH} characters.")
    if len(comment) < min_length:
        raise DarajaError(f"{name} must be at least {min_length} characters.")


def _validate_amount(amount: int | float) -> None:
    """Validate payment amount."""
    if not isinstance(amount, (int, float)):
        raise InvalidPaymentAmountError("Provide a valid payment amount")

    if isinstance(amount, float) and not amount.is_integer():
        raise InvalidPaymentAmountError("Provide a valid payment amount")

    if amount <= 0:
        raise InvalidPaymentAmountError("Amount must be greater than 0")
