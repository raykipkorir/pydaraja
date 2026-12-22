"""Encryption of the initiator password."""

import base64
from pathlib import Path


def encrypt_initiator_password(password: str, certificate_path: str | Path) -> str:
    """Create the security credential for an initiator.

    Needs the security extra: pip install "pydaraja[security]"

    :param password: Password of the API initiator
    :param certificate_path: M-PESA certificate from the Daraja portal. Sandbox and
        production have different certificates
    """
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
    except ImportError as error:
        msg = 'Install the security extra first: pip install "pydaraja[security]"'
        raise ImportError(msg) from error

    data = Path(certificate_path).read_bytes()
    if b"-----BEGIN CERTIFICATE-----" in data:
        certificate = x509.load_pem_x509_certificate(data)
    else:
        certificate = x509.load_der_x509_certificate(data)

    public_key = certificate.public_key()
    if not isinstance(public_key, rsa.RSAPublicKey):
        raise ValueError("The certificate must have an RSA public key.")
    encrypted = public_key.encrypt(password.encode(), padding.PKCS1v15())
    return base64.b64encode(encrypted).decode()
