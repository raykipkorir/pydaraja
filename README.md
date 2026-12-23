# pydaraja
[![PyPI version](https://img.shields.io/pypi/v/pydaraja.svg)](https://pypi.org/project/pydaraja/)
[![Python versions](https://img.shields.io/pypi/pyversions/pydaraja.svg)](https://pypi.org/project/pydaraja/)
[![Tests](https://img.shields.io/github/actions/workflow/status/raykipkorir/pydaraja/python-app.yml?branch=main&label=tests)](https://github.com/raykipkorir/pydaraja/actions/workflows/python-app.yml?query=branch%3Amain)
[![Coverage: 100%](https://img.shields.io/badge/coverage-100%25-brightgreen.svg)](https://github.com/raykipkorir/pydaraja/actions/workflows/python-app.yml?query=branch%3Amain)
[![Downloads](https://img.shields.io/pypi/dm/pydaraja.svg)](https://pypistats.org/packages/pydaraja)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/raykipkorir/pydaraja/blob/main/LICENSE)
## Description
A Python client for M-PESA's Daraja API that renews access tokens, retries only what is safe to resend, supports multiple tenants, and raises clear errors.

It supports these Daraja services:
- **STK push** (Lipa na M-PESA Online, also called M-PESA Express): prompt a customer to pay from their phone, to a PayBill or till number
- **STK push query**: check the status of that payment
- **Transaction status**: find out what happened to any M-PESA transaction on your shortcode
- **Account balance**: check the balances of your own M-PESA accounts

## Installation
Requires Python 3.10 or newer.

```
pip install -U pydaraja
```

## Usage
1. Lipa na Mpesa Online API (STK push) and STK push query API.


```python
from pydaraja import MpesaPaymentGateway

# Create MpesaPaymentGateway instance
mpesa = MpesaPaymentGateway(
    api_host="https://sandbox.safaricom.co.ke",
    consumer_key="consumer_key",
    consumer_secret="consumer_secret",
    business_shortcode="business_shortcode",
    passkey="passkey",
    callback_url="your_callback_url",
    account_reference="MyShop" # name of your business, max 12 characters
)

# Trigger STK push prompt
response = mpesa.trigger_stk_push(phone_number="+254700000000", amount=1)

print(response.checkout_request_id)  # ws_CO_18072024175449513769356298

# Once the customer has had time to respond, check whether they paid
status = mpesa.query_stk_push(response.checkout_request_id)

if status.succeeded:
    print("Paid")
else:
    print(status.result_code, status.result_description)  # 1032 Request cancelled by user
```

Phone numbers can start with `+254`, `254` or `0`, or have no prefix, such as `712345678`.

### Responses
`trigger_stk_push` returns an `StkPushResponse` and `query_stk_push` returns an `StkPushStatus`. Both are in `pydaraja.results`.

| Attribute | Daraja's field | Available on |
|---|---|---|
| `checkout_request_id` | `CheckoutRequestID` | Both |
| `merchant_request_id` | `MerchantRequestID` | Both |
| `response_code` | `ResponseCode` | Both |
| `response_description` | `ResponseDescription` | Both |
| `customer_message` | `CustomerMessage` | `StkPushResponse` |
| `result_code` | `ResultCode` | `StkPushStatus` |
| `result_description` | `ResultDesc` | `StkPushStatus` |
| `succeeded` | `True` if `ResultCode` is `0` | `StkPushStatus` |

- An `StkPushResponse` only means that Daraja accepted the request, not that the customer paid. Use the callback or `query_stk_push` for that.
- Codes are always text, such as `"0"`.
- `checkout_request_id`, `result_code` and `succeeded` raise `DarajaError` if Daraja left the field out. The others are `None`.
- Both are also `requests` responses, so `response.json()` and `response.status_code` still work.

### Account reference per payment
The gateway's `account_reference` is used by default. Pass one to `trigger_stk_push` to identify a single payment, such as an order number.
Daraja allows at most 12 characters; longer values raise `InvalidAccountReferenceError`.

```python
mpesa.trigger_stk_push(
    phone_number="+254700000000", amount=1, account_reference="ORDER1042"
)
```

### Buy Goods (till numbers)
STK push uses PayBill by default. To collect payments to a till, pass the transaction type and till number.
`business_shortcode` is then the store/head office number that the passkey belongs to.

```python
from pydaraja import MpesaPaymentGateway
from pydaraja.constants import TransactionType

mpesa = MpesaPaymentGateway(
    ...,
    transaction_type=TransactionType.BUY_GOODS,
    till_number="till_number",
)
```

### Multiple tenants
Each gateway instance collects payments for one business. If your app serves several businesses, create one instance per tenant with that tenant's own details. The money goes straight from the customer to the tenant's PayBill or till, so your app never holds it.

Each tenant has to complete Go Live on the Daraja portal for their shortcode, then give you these details:

| Detail | Notes |
|---|---|
| Consumer key and secret | From the tenant's production app on Daraja |
| Business shortcode | The PayBill number, or the store/head office number for a till |
| Passkey | Sent by email after Go Live |
| Till number | Tills only |

```python
from pydaraja import MpesaPaymentGateway
from pydaraja.constants import TransactionType

gateways = {}


def get_gateway(tenant):
    """Return the tenant's gateway, creating it the first time."""
    if tenant.id not in gateways:
        gateways[tenant.id] = MpesaPaymentGateway(
            api_host="https://api.safaricom.co.ke",
            consumer_key=tenant.consumer_key,
            consumer_secret=tenant.consumer_secret,
            business_shortcode=tenant.shortcode,
            passkey=tenant.passkey,
            callback_url=f"https://yourapp.com/mpesa/callback/{tenant.id}",
            account_reference=tenant.short_name,  # max 12 characters
            transaction_type=(
                TransactionType.BUY_GOODS
                if tenant.till_number
                else TransactionType.PAYBILL
            ),
            till_number=tenant.till_number or None,
        )
    return gateways[tenant.id]


# order is a record in your own database
response = get_gateway(order.tenant).trigger_stk_push(
    phone_number="+254700000000", amount=order.total, account_reference=order.number
)
checkout_request_id = response.checkout_request_id  # save with the order
```

- Reuse each tenant's instance, since creating one requests a new access token. Remove it from `gateways` when the tenant changes their details.
- Look up the tenant from the order in your database, not from a value sent by the browser. If a tenant's setup is incomplete, show an error rather than using another tenant's details.
- Encrypt consumer secrets and passkeys in your database.
- Match callbacks to orders by `CheckoutRequestID`. Don't rely on the tenant ID in the URL alone, because anyone can call that URL.

### Access tokens and retries
The gateway gets an access token when you create it and renews it shortly before it expires, so you can keep one instance for the life of your app. If Daraja rejects the token early, the gateway gets a new one and sends the request again once. One instance can be shared between threads.

Access token requests, `query_stk_push`, `transaction_status` and `account_balance` are tried up to 5 times with growing delays if they fail with a 500, 502, 503 or 504, except for errors that a retry can't fix, such as wrong credentials. A call can therefore take a while to return when Daraja is having problems.

`trigger_stk_push` sends the prompt request only once, because a resend could prompt the customer twice. If it fails with a server error or times out, the prompt may still have reached the customer, so don't trigger another one straight away.

### Errors
Catch `DarajaError` to handle every error that pydaraja raises when you make a call. It has Daraja's HTTP status and error code, or `None` if there was no response, such as when a phone number is invalid.

```python
from pydaraja.exceptions import DarajaError

try:
    response = mpesa.trigger_stk_push(phone_number="+254700000000", amount=1)
except DarajaError as error:
    print(error, error.status_code, error.error_code)
```

Network problems, such as a timeout, raise exceptions from `requests` instead. Catch `requests.RequestException` for those.

These more specific exceptions are also in `pydaraja.exceptions`, and are all types of `DarajaError`:

| Exception | Raised when |
|---|---|
| `ClientError` | The consumer key or secret is wrong |
| `InvalidCredentialsError` | The business shortcode or passkey is wrong |
| `InvalidUrlError` | The API host can't be reached when getting an access token |
| `InvalidPhoneNumberError` | The phone number is not valid |
| `InvalidPaymentAmountError` | The amount is not a whole number greater than 0 |
| `InvalidAccountReferenceError` | The account reference is empty or longer than 12 characters |
| `InvalidCallbackUrlError` | Daraja rejects the callback URL |
| `InvalidCheckoutRequestIdError` | No transaction matches the checkout request ID |
| `IdempotencyError` | The customer already has a transaction in progress |
| `MissingSettingError` | The gateway was created without a setting that the call needs, such as `passkey` |

Any other error response, including server errors, raises `DarajaError` itself with Daraja's error message and the status code.

### Transaction status
Use this to find out what happened to a transaction when its callback never arrived. It works for any M-PESA transaction on your shortcode, while `query_stk_push` only covers STK push.

It needs the [initiator settings](#initiator-settings-and-results) below, with the Transaction Status query ORG API role on the initiator.

```python
mpesa = MpesaPaymentGateway(
    api_host="https://sandbox.safaricom.co.ke",
    consumer_key="consumer_key",
    consumer_secret="consumer_secret",
    business_shortcode="business_shortcode",
    initiator_name="initiator_name",
    security_credential="security_credential",
    result_url="https://yourapp.com/mpesa/result",
    queue_timeout_url="https://yourapp.com/mpesa/timeout",
)

# transaction_id is the M-PESA receipt number
response = mpesa.transaction_status(transaction_id="NEF61H8J60")
print(response.originator_conversation_id)  # save it to match the result
```

If you have no receipt number, pass `original_conversation_id` instead. This is the originator conversation ID of the request that made the transaction, such as a B2C payment.

The response only means that Daraja accepted the request. It posts the answer to your `result_url`:

```python
from pydaraja.results import parse_result

result = parse_result(payload)  # the JSON that Daraja posted
if result.succeeded:
    print(result.parameters["TransactionStatus"])  # Completed
    print(result.parameters["ReceiptNo"], result.parameters["Amount"])
else:
    print(result.result_code, result.result_description)
```

- `result.succeeded` means that the lookup worked, **not** that the payment did. Check `TransactionStatus` for that. Final statuses are `Completed`, `Cancelled`, `Declined` and `Expired`.
- Match results to requests by `result.originator_conversation_id`, and ignore any you didn't ask for, because anyone can call your result URL.
- `remarks` and `occasion` are optional comments of at most 100 characters each.

### Account balance
Use this to check how much money your business has in M-PESA, such as before sending payouts. It can't check a customer's balance.

It needs the same [initiator settings](#initiator-settings-and-results) as transaction status, with the Balance Query ORG API role on the initiator.

```python
response = mpesa.account_balance()
print(response.originator_conversation_id)  # save it to match the result
```

Daraja posts the balances to your `result_url`:

```python
from pydaraja.results import parse_account_balance, parse_result

result = parse_result(payload)  # the JSON that Daraja posted
if result.succeeded:
    balances = parse_account_balance(result.parameters["AccountBalance"])
    print(balances["Utility Account"].available)  # 228037.00
else:
    print(result.result_code, result.result_description)
```

Each balance has a `name`, a `currency`, and `current`, `available`, `reserved` and `uncleared` amounts as `Decimal`. Use `available` for money that you can spend.

| Account | Holds |
|---|---|
| `Utility Account` | Payments from customers on a PayBill, or money for payouts on a B2C shortcode. Daraja calls it the Merchant account on tills |
| `Working Account` | Money waiting to be moved to your bank |
| `Charges Paid Account` | M-PESA charges, so it is usually negative |
| `Organization Settlement Account` | PayBill money after charges, on its way to the working account |

Accounts differ between shortcodes, so print `balances` once to see the exact names for yours.

### Initiator settings and results
Transaction status and account balance requests are made on behalf of an API user, called an initiator, and Daraja sends their results to your app later. Daraja's B2C API works the same way, but pydaraja doesn't offer it yet.

**Settings.** The gateway accepts `initiator_name`, `security_credential`, `result_url` and `queue_timeout_url`. Only `api_host`, the consumer key and secret, and the shortcode are needed to create a gateway. Anything else that a call needs is checked when you make the call.

**Security credential.** This is the initiator's password, encrypted with M-PESA's certificate from the Daraja portal. The portal can create it for you, or you can use the optional `security` extra:

```
pip install -U "pydaraja[security]"
```

```python
from pydaraja.security import encrypt_initiator_password

security_credential = encrypt_initiator_password("initiator_password", "certificate.cer")
```

The initiator's password is valid for 90 days. Create a new security credential each time it changes.

**Results.** `parse_result` reads the JSON that Daraja posts to your result URL:

| Attribute | Contents |
|---|---|
| `succeeded` | `True` if `result_code` is `"0"` |
| `result_code`, `result_description` | Outcome of the request |
| `originator_conversation_id`, `conversation_id` | The same IDs as in the response to your request |
| `transaction_id` | M-PESA's ID for the request |
| `parameters` | The details you asked for, by Daraja's names |
| `reference_data` | Extra data sent with the request, such as `Occasion` |

Daraja sometimes sends the same parameter twice, such as `DebitPartyName`. Those have a list of values.

## Daraja API Environments
Sandbox(Test environment) - https://sandbox.safaricom.co.ke

Production(Live environment for real transactions) - https://api.safaricom.co.ke

## Contributing
To contribute to this project, we kindly request you to review the [CONTRIBUTING.md](https://github.com/raykipkorir/pydaraja/blob/main/CONTRIBUTING.md)  file for detailed guidelines.


## License
This python package is available as open source under the terms of the [MIT License](https://opensource.org/license/mit/)
