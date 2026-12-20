"""Negative control: algorithm names in text must not produce findings."""

# RSA, ECC, Diffie-Hellman, and AES mentioned in comments are not API references.
DESCRIPTION = "This text mentions RSA and AES without importing cryptography."


def greet(name):
    return f"Hello, {name}!"
