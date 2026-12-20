"""Scan-only elliptic-curve fixture with an import alias."""

if False:
    from cryptography.hazmat.primitives.asymmetric import ec as curves

    key = curves.generate_private_key(curves.SECP256R1())
