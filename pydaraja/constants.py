"""Constants."""

from enum import Enum

IDEMPOTENCY_ERROR_CODES = ("500.001.1001", "500.003.02")
CLIENT_ERROR_CODES = ("500.001.1001",)
DUPLICATE_REQUEST_ERROR_CODE = "500.002.1001"
# shares its error code with genuine server errors, so it needs the message
URLS_REGISTERED_MESSAGE = "urls are already registered"
# each API has its own code for a rejected access token
INVALID_TOKEN_ERROR_CODES = ("400.003.01", "401.002.01", "404.001.03")
# refresh the token slightly early so it can't expire while a request is in flight
TOKEN_EXPIRY_MARGIN_SECONDS = 60
MAX_ACCOUNT_REFERENCE_LENGTH = 12
# the longest Remarks and Occasion that Daraja accepts
MAX_COMMENT_LENGTH = 100
# tells Daraja that PartyA is a business shortcode
SHORTCODE_IDENTIFIER_TYPE = "4"
# what M-PESA does with a payment if the validation URL doesn't answer in time
C2B_RESPONSE_TYPES = ("Completed", "Cancelled")


class TransactionType(Enum):
    """STK push transaction types."""

    PAYBILL = "CustomerPayBillOnline"
    BUY_GOODS = "CustomerBuyGoodsOnline"


class B2cPaymentType(Enum):
    """What a B2C payment is for."""

    BUSINESS = "BusinessPayment"
    SALARY = "SalaryPayment"
    # the customer's M-PESA message congratulates them
    PROMOTION = "PromotionPayment"


class C2bRejection(Enum):
    """Reasons for rejecting a payment at your validation URL."""

    INVALID_PHONE_NUMBER = "C2B00011"
    INVALID_ACCOUNT_NUMBER = "C2B00012"
    INVALID_AMOUNT = "C2B00013"
    INVALID_KYC_DETAILS = "C2B00014"
    INVALID_SHORTCODE = "C2B00015"
    OTHER = "C2B00016"


class DarajaErrorMessages(Enum):
    """Daraja Error Messages."""

    INVALID_PHONE_NUMBER = "Bad Request - Invalid PhoneNumber"
    INVALID_AMOUNT = "Bad Request - Invalid Amount"
    INVALID_CALLBACK_URL = "Bad Request - Invalid CallBackURL"
    INVALID_CHECKOUT_REQUEST_ID = "This transaction does not exist"
    IDEMPOTENCY_ERROR_MSG = "Unable to lock subscriber, a transaction is already in process for the current subscriber"
    WRONG_CREDENTIALS = "Wrong credentials"
