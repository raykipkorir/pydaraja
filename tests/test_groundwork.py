"""Settings, token recovery, credential and result parsing tests."""

import base64
import builtins
import datetime
import pickle
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.x509.oid import NameOID

from pydaraja import MpesaPaymentGateway
from pydaraja.exceptions import DarajaError, MissingSettingError
from pydaraja.results import parse_result
from pydaraja.security import encrypt_initiator_password

from .conftest import CONFIG, make_response, token

REQUIRED = {
    key: CONFIG[key]
    for key in ("api_host", "consumer_key", "consumer_secret", "business_shortcode")
}


# settings


def test_gateway_needs_only_the_required_settings(http):
    MpesaPaymentGateway(**REQUIRED)


def test_api_host_is_required(http):
    with pytest.raises(ValueError, match="api_host"):
        MpesaPaymentGateway("key", "secret", "174379")


def test_positional_arguments_keep_their_order(http):
    mpesa = MpesaPaymentGateway("key", "secret", "1", "pass", "host", "url", "REF")
    assert (mpesa.passkey, mpesa.api_host) == ("pass", "host")
    assert (mpesa.callback_url, mpesa.account_reference) == ("url", "REF")


@pytest.mark.parametrize("missing", ["passkey", "callback_url", "account_reference"])
def test_stk_push_names_the_missing_setting(http, missing):
    config = {key: value for key, value in CONFIG.items() if key != missing}
    with pytest.raises(MissingSettingError, match=missing):
        MpesaPaymentGateway(**config).trigger_stk_push("0700000000", 1)
    http.post.assert_not_called()


def test_stk_push_reference_can_replace_the_default(http):
    config = {k: v for k, v in CONFIG.items() if k != "account_reference"}
    MpesaPaymentGateway(**config).trigger_stk_push(
        "0700000000", 1, account_reference="ORDER1"
    )
    assert http.post.call_args.kwargs["json"]["AccountReference"] == "ORDER1"


def test_status_query_needs_the_passkey(http):
    with pytest.raises(MissingSettingError, match="passkey"):
        MpesaPaymentGateway(**REQUIRED).query_stk_push("ws_CO_1")


# access tokens


@pytest.mark.parametrize(
    ("status", "code"),
    [(400, "400.003.01"), (401, "401.002.01"), (404, "404.001.03")],
)
def test_rejected_token_is_replaced_once(http, status, code):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.get.return_value = token("token-2")
    http.post.side_effect = [
        make_response(status, {"errorCode": code, "errorMessage": "Invalid token"}),
        make_response(),
    ]

    mpesa.trigger_stk_push("0700000000", 1)

    sent = [c.kwargs["headers"]["Authorization"] for c in http.post.call_args_list]
    assert len(sent) == 2
    assert sent[1] == "Bearer token-2"
    assert http.get.call_count == 2


def test_token_rejected_twice_raises(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.get.return_value = token("token-2")
    http.post.return_value = make_response(404, {"errorCode": "404.001.03"})

    with pytest.raises(DarajaError) as caught:
        mpesa.query_stk_push("ws_CO_1")
    assert caught.value.error_code == "404.001.03"
    assert http.post.call_count == 2


def test_threads_share_one_renewal(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    threads = 8
    barrier = threading.Barrier(threads)

    def post(*args, headers, **kwargs):
        if headers["Authorization"] == "Bearer token-1":
            barrier.wait(timeout=5)  # every thread is rejected at the same time
            return make_response(404, {"errorCode": "404.001.03"})
        return make_response()

    http.get.return_value = token("token-2")
    http.post.side_effect = post
    with ThreadPoolExecutor(threads) as pool:
        results = list(pool.map(mpesa.query_stk_push, ["ws_CO_1"] * threads))

    assert all(result.status_code == 200 for result in results)
    assert http.get.call_count == 2


def test_gateway_can_be_pickled(http):
    mpesa = pickle.loads(pickle.dumps(MpesaPaymentGateway(**CONFIG)))
    http.clock.return_value = 10_000.0
    assert mpesa.query_stk_push("ws_CO_1").status_code == 200


# retries


@pytest.mark.parametrize(
    "body",
    [
        {
            "errorCode": "500.002.1001",
            "errorMessage": "Duplicate OriginatorConversationID.",
        },
        {
            "errorCode": "500.003.1001",
            "errorMessage": "Urls are already registered.",
        },
    ],
)
def test_requests_that_cannot_succeed_are_not_retried(http, body):
    mpesa = MpesaPaymentGateway(**CONFIG)
    http.post.return_value = make_response(500, body)
    with pytest.raises(DarajaError):
        mpesa.query_stk_push("ws_CO_1")
    assert http.post.call_count == 1


def test_internal_server_error_is_still_retried(http):
    mpesa = MpesaPaymentGateway(**CONFIG)
    body = {"errorCode": "500.003.1001", "errorMessage": "Internal Server Error"}
    http.post.side_effect = [make_response(500, body), make_response()]
    assert mpesa.query_stk_push("ws_CO_1").status_code == 200


# security credential


def make_certificate(key):
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    now = datetime.datetime(2026, 1, 1)
    return (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=1))
        .sign(key, hashes.SHA256())
    )


@pytest.mark.parametrize("encoding", ["PEM", "DER"])
def test_credential_decrypts_to_the_password(tmp_path, encoding):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    path = tmp_path / "certificate.cer"
    encoding = getattr(serialization.Encoding, encoding)
    path.write_bytes(make_certificate(key).public_bytes(encoding))

    credential = encrypt_initiator_password("Safaricom123#", path)

    decrypted = key.decrypt(base64.b64decode(credential), padding.PKCS1v15())
    assert decrypted == b"Safaricom123#"


def test_credential_needs_an_rsa_certificate(tmp_path):
    certificate = make_certificate(ec.generate_private_key(ec.SECP256R1()))
    path = tmp_path / "certificate.cer"
    path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    with pytest.raises(ValueError, match="RSA"):
        encrypt_initiator_password("password", path)


def test_missing_cryptography_explains_the_extra(tmp_path):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.startswith("cryptography"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    with patch("builtins.__import__", fake_import):
        with pytest.raises(ImportError, match=r"pydaraja\[security\]"):
            encrypt_initiator_password("password", tmp_path / "certificate.cer")


# results


def test_parse_result():
    result = parse_result(
        {
            "Result": {
                "ConversationID": "AG_1",
                "OriginatorConversationID": "3213-1",
                "ReferenceData": {"ReferenceItem": {"Key": "Occasion"}},
                "ResultCode": 0,
                "ResultDesc": "Processed.",
                "ResultParameters": {
                    "ResultParameter": [
                        {"Key": "DebitPartyName", "Value": "600310 - Shop"},
                        {"Key": "DebitPartyName", "Value": "254700000000 - Jane"},
                        {"Key": "TransactionReason"},
                        {"Key": "Amount", "Value": "300"},
                    ]
                },
                "ResultType": 0,
                "TransactionID": "MBN0000000",
            }
        }
    )
    assert result.succeeded
    assert result.result_code == "0"
    assert result.result_description == "Processed."
    assert result.conversation_id == "AG_1"
    assert result.originator_conversation_id == "3213-1"
    assert result.transaction_id == "MBN0000000"
    assert result.parameters == {
        "DebitPartyName": ["600310 - Shop", "254700000000 - Jane"],
        "TransactionReason": None,
        "Amount": "300",
    }
    assert result.reference_data == {"Occasion": None}


@pytest.mark.parametrize(
    ("code", "expected", "succeeded"),
    [("0", "0", True), (2001, "2001", False), ("SFC_IC0003", "SFC_IC0003", False)],
)
def test_result_codes_can_be_numbers_or_text(code, expected, succeeded):
    result = parse_result({"Result": {"ResultCode": code}})
    assert result.result_code == expected
    assert result.succeeded is succeeded
    assert result.parameters == {}


@pytest.mark.parametrize(
    "payload",
    [
        {},
        None,
        [],
        {"Result": None},
        {"Result": {}},
        {
            "Result": {
                "ResultCode": 0,
                "ResultParameters": {"ResultParameter": [{"Value": 1}]},
            }
        },
    ],
)
def test_invalid_results_raise(payload):
    with pytest.raises(DarajaError, match="Not a valid"):
        parse_result(payload)
