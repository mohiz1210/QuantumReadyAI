"""Scan-only AES-GCM comparison; a finding is not a vulnerability label."""

if False:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    key = AESGCM.generate_key(bit_length=256)
