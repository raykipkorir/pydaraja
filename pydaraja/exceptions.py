"""Custom exceptions."""


class DarajaError(Exception):
    """Base class for pydaraja errors.

    :param status_code: HTTP status of Daraja's response, or None if the error was
        raised without one, e.g. for an invalid phone number
    :param error_code: Daraja's errorCode, or None if it didn't send one
    """

    def __init__(
        self,
        *args,
        status_code: int | None = None,
        error_code: str | None = None,
    ) -> None:
        super().__init__(*args)
        self.status_code = status_code
        self.error_code = error_code


class ClientError(DarajaError):
    pass


class IdempotencyError(DarajaError):
    pass


class InvalidCredentialsError(DarajaError):
    pass


class InvalidUrlError(DarajaError):
    pass


class InvalidPaymentAmountError(DarajaError):
    pass


class InvalidPhoneNumberError(DarajaError):
    pass


class InvalidCallbackUrlError(DarajaError):
    pass


class InvalidCheckoutRequestIdError(DarajaError):
    pass


class InvalidAccountReferenceError(DarajaError):
    pass


class MissingSettingError(DarajaError):
    """The gateway was created without a setting that the call needs."""
