# pydaraja
[![PyPI version](https://badge.fury.io/py/pydaraja.svg)](https://badge.fury.io/py/pydaraja)
[![Wheel Status](https://img.shields.io/badge/wheel-yes-green.svg)](https://pypi.python.org/pypi/pydaraja/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
## Description
This Python wrapper allows developers to seamlessly interact with the MPESA's Daraja API and manage payment requests within their Python applications.

 It streamlines and abstracts the complexity of integrating with the MPESA's Daraja API, providing developers with a convenient and efficient means of handling payment transactions

Daraja API services offered by pydaraja are:
- Lipa na M-PESA online API also known as M-PESA express (STK Push/NI push)
- STK push query API -> Used to check the status of Lipa na Mpesa online payment

More services will come soon.

## Installation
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

print(response.json())
# Output
{
    'MerchantRequestID': '2654-4b64-97ff-b827b542881d164797',
    'CheckoutRequestID': 'ws_CO_18072024175449513769356298',
    'ResponseCode': '0',
    'ResponseDescription': 'Success. Request accepted for processing',
    'CustomerMessage': 'Success. Request accepted for processing'
}


# use checkout_request_id from the above stk push as parameter for the function below
response = mpesa.query_stk_push(checkout_request_id=your_checkout_request_id)

print(response.json())
# Output
{
    'ResponseCode': '0',
    'ResponseDescription': 'The service request has been accepted successsfully',
    'MerchantRequestID': '2654-4b64-97ff-b827b542881d164797',
    'CheckoutRequestID': 'ws_CO_18072024175449513769356298',
    'ResultCode': '0',
    'ResultDesc': 'The service request is processed successfully.'
 }
```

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

### Access tokens and retries
The gateway gets an access token when you create it and renews it shortly before it expires, so you can keep one instance for the life of your app.

Access token requests and `query_stk_push` are tried up to 5 times with growing delays if they fail with a 500, 502, 503 or 504, except for errors that a retry can't fix, such as wrong credentials. A call can therefore take a while to return when Daraja is having problems.

`trigger_stk_push` sends the prompt request only once, because a resend could prompt the customer twice. If it fails with a server error or times out, the prompt may still have reached the customer, so don't trigger another one straight away.

### Errors
These exceptions are in `pydaraja.exceptions`:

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

Any other error response, including server errors, raises a plain `Exception` with Daraja's error message and the status code.

## Daraja API Environments
Sandbox(Test environment) - https://sandbox.safaricom.co.ke

Production(Live environment for real transactions) - https://api.safaricom.co.ke

## Contributing
To contribute to this project, we kindly request you to review the [CONTRIBUTING.md](https://github.com/raykipkorir/pydaraja/blob/main/CONTRIBUTING.md)  file for detailed guidelines.


## License
This python package is available as open source under the terms of the [MIT License](https://opensource.org/license/mit/)
