"""Inventory demonstration. The scanner parses this file without running it.

These ordinary library references provide import and call evidence for the UI.
This example is not a migration recommendation or a complete application.
"""

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def create_signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def create_encryption_key():
    return AESGCM.generate_key(bit_length=256)
