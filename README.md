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
- **C2B**: get notified when customers pay your PayBill or till directly, and optionally accept or reject each payment
- **B2C**: send money from your business to customers, such as refunds, salaries and prizes

## Installation
Requires Python 3.10 or newer.

```
pip install -U pydaraja
```

Or, in a project that uses [uv](https://docs.astral.sh/uv/):

```
uv add pydaraja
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

Don't use words such as `mpesa` or `safaricom` in any URL that you give Daraja, since it may not send anything to them. In production, URLs must start with `https://`.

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

- An `StkPushResponse` only means that Daraja accepted the request, not that the customer paid. Use the [callback](#stk-push-callback) or `query_stk_push` for that.
- Codes are always text, such as `"0"`.
- `checkout_request_id`, `result_code` and `succeeded` raise `DarajaError` if Daraja left the field out. The others are `None`.
- Both are also `requests` responses, so `response.json()` and `response.status_code` still work.

### STK push callback
Daraja posts the outcome of each prompt to your `callback_url`:

```python
from pydaraja.results import parse_stk_callback

callback = parse_stk_callback(payload)  # the JSON that Daraja posted
if callback.succeeded:
    print(callback.receipt_number, callback.amount, callback.phone_number)
else:
    print(callback.result_code, callback.result_description)  # 1032 Request cancelled by user
```

It also has `checkout_request_id`, `merchant_request_id` and `transaction_date`, which is text such as `"20191219102115"`. `amount` is a `Decimal`. `amount`, `receipt_number`, `transaction_date` and `phone_number` are `None` if the customer didn't pay.

- Match callbacks to payments by `checkout_request_id`, and ignore any that you didn't ask for.
- Anyone who knows the URL can post to it. Before handing over anything valuable, check the payment with `query_stk_push`.
- `parse_stk_callback` raises `DarajaError` if the payload is not an STK push callback.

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
            callback_url=f"https://yourapp.com/payments/callback/{tenant.id}",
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

Access token requests, `query_stk_push`, `transaction_status`, `account_balance` and `register_c2b_urls` are tried up to 5 times with growing delays if they fail with a 500, 502, 503 or 504, except for errors that a retry can't fix, such as wrong credentials. A call can therefore take a while to return when Daraja is having problems.

`trigger_stk_push` sends the prompt request only once, because a resend could prompt the customer twice. If it fails with a server error or times out, the prompt may still have reached the customer, so don't trigger another one straight away. `send_b2c_payment` also sends only once, because a resend could pay twice.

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
| `PaymentOutcomeUnknownError` | A B2C payment may or may not have been made. See [B2C](#b2c-sending-money) |
| `MissingSettingError` | The gateway was created without a setting that the call needs, such as `passkey` |

Any other error response, including server errors, raises `DarajaError` itself with Daraja's error message and the status code.

### C2B (direct payments)
Customers can pay your PayBill or till from their M-PESA menu, without an STK push. Register two URLs for Daraja to tell your app about those payments:

```python
mpesa.register_c2b_urls(
    confirmation_url="https://yourapp.com/payments/confirmation",
    validation_url="https://yourapp.com/payments/validation",
)
```

This only needs the consumer key and secret and the shortcode. In production you can register once per shortcode. To change the URLs, delete them on the Daraja portal first, under Self Services > URL Management.

**Confirmation.** Daraja posts each completed payment to your confirmation URL:

```python
from pydaraja.c2b import parse_c2b_payment

payment = parse_c2b_payment(payload)  # the JSON that Daraja posted
print(payment.transaction_id, payment.amount, payment.account_reference)
```

It also has `business_shortcode`, `transaction_type`, `transaction_time`, `account_balance` (yours, after the payment), `phone_number` (partly hidden by Daraja), `first_name`, `middle_name`, `last_name`, `invoice_number` and `third_party_transaction_id`. Details that Daraja leaves empty are `None`.

- STK push payments to the same shortcode can arrive here too. Save `transaction_id`, which is the M-PESA receipt number, and skip any that you already have, so that you don't count a payment twice.
- Anyone who knows the URL can post to it, so keep it private. Before handing over anything valuable, check the payment with [transaction status](#transaction-status).

**Validation (optional).** M-PESA can ask your app before it completes a payment, so that you can reject a wrong account number or amount. This is off until you ask Safaricom to turn it on for your shortcode, by emailing apisupport@safaricom.co.ke. Return one of these as the JSON response from your validation URL:

```python
from pydaraja.c2b import accept_c2b_payment, parse_c2b_payment, reject_c2b_payment
from pydaraja.constants import C2bRejection


def validate(payload):
    payment = parse_c2b_payment(payload)
    if not account_exists(payment.account_reference):  # your own check
        return reject_c2b_payment(C2bRejection.INVALID_ACCOUNT_NUMBER)
    return accept_c2b_payment()
```

The other reasons are `INVALID_PHONE_NUMBER`, `INVALID_AMOUNT`, `INVALID_KYC_DETAILS`, `INVALID_SHORTCODE` and `OTHER`, which is the default.

Your app has about 8 seconds to answer. After that, M-PESA completes the payment, or cancels it if you registered the URLs with `response_type="Cancelled"`.

**Testing.** In the sandbox, `simulate_c2b` acts as a customer paying you. Register your URLs first:

```python
mpesa.simulate_c2b(phone_number="254708374149", amount=1, account_reference="ORDER1042")
```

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
    result_url="https://yourapp.com/payments/result",
    queue_timeout_url="https://yourapp.com/payments/timeout",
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

### B2C (sending money)
Use this to pay customers, such as for refunds, salaries and prizes. The money comes from your shortcode's utility account.

It needs the same [initiator settings](#initiator-settings-and-results) as transaction status, with the ORG B2C API initiator role on the initiator. The shortcode must be allowed to send money, which you apply for with Safaricom.

```python
import uuid

payment_id = str(uuid.uuid4())
# save payment_id with the refund in your database before sending

response = mpesa.send_b2c_payment(
    phone_number="+254700000000",
    amount=100,
    originator_conversation_id=payment_id,
)
```

The response only means that Daraja accepted the request. It posts the outcome to your `result_url`:

```python
from pydaraja.results import parse_result

result = parse_result(payload)  # the JSON that Daraja posted
# find the payment by result.originator_conversation_id
if result.succeeded:
    print("Paid", result.transaction_id)  # M-PESA receipt number
else:
    print(result.result_code, result.result_description)
```

- For salaries and promotions, pass `payment_type=B2cPaymentType.SALARY` or `B2cPaymentType.PROMOTION`, from `pydaraja.constants`. The default is `BUSINESS`.
- `remarks` (2 to 100 characters) and `occasion` (at most 100) are optional comments.
- Daraja's docs give limits of KES 10 to 250,000 per payment.
- Anyone who knows your result URL can post to it, so keep it private and ignore results for payments you didn't send.

**Avoid paying twice.** If the connection drops or Daraja has a server error, the payment may still have been made. You then get a `PaymentOutcomeUnknownError`:

```python
from pydaraja.exceptions import DarajaError, PaymentOutcomeUnknownError

try:
    mpesa.send_b2c_payment("+254700000000", 100, originator_conversation_id=payment_id)
except PaymentOutcomeUnknownError as error:
    # don't pay again yet: find out what happened first
    mpesa.transaction_status(
        original_conversation_id=error.originator_conversation_id
    )
except DarajaError as error:
    print("Not sent:", error)
```

- Never retry with a new ID until you know that the first payment failed. Daraja rejects an ID that it has already seen, so resending with the **same** ID is the safe way to retry.
- That rejection also raises `PaymentOutcomeUnknownError`, with the `error_code` `500.002.1001`. It means that Daraja already has the payment.
- Treat a payment as unknown too if no result arrives, or if Daraja calls your `queue_timeout_url`.
- If you leave out `originator_conversation_id`, pydaraja generates one. You then can't look the payment up if your app crashes before saving it, so pass your own.

### Initiator settings and results
Transaction status, account balance and B2C requests are made on behalf of an API user, called an initiator, and Daraja sends their results to your app later.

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
