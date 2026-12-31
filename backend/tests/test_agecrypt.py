"""The age format, checked against the reference implementation in both directions."""

import os

import pyrage
import pytest

from goodfood.agecrypt import CHUNK, AgeError, decrypt_bytes, encrypt_bytes

SIZES = [0, 1, CHUNK - 1, CHUNK, CHUNK + 1, 3 * CHUNK, 3 * CHUNK + 17]
KEY = "correct horse battery"


@pytest.mark.parametrize("size", SIZES)
def test_what_we_encrypt_the_reference_decrypts(size: int) -> None:
    data = os.urandom(size)
    assert pyrage.passphrase.decrypt(encrypt_bytes(data, KEY, work_factor=10), KEY) == data


# The reference always uses its full scrypt work factor, seconds for each call, so it encrypts only the
# cases that differ for the reader: nothing, a payload that ends exactly on a chunk, and a partial tail.
@pytest.mark.parametrize("size", [0, CHUNK, 3 * CHUNK + 17])
def test_what_the_reference_encrypts_we_decrypt(size: int) -> None:
    data = os.urandom(size)
    assert decrypt_bytes(pyrage.passphrase.encrypt(data, KEY), KEY) == data


@pytest.mark.parametrize("size", SIZES)
def test_every_chunk_boundary_survives_a_round_trip(size: int) -> None:
    data = os.urandom(size)
    assert decrypt_bytes(encrypt_bytes(data, KEY, work_factor=10), KEY) == data


def test_a_wrong_passphrase_or_a_damaged_file_is_refused() -> None:
    sealed = encrypt_bytes(b"what is at home" * 1000, "right one", work_factor=10)
    with pytest.raises(AgeError):
        decrypt_bytes(sealed, "wrong one")
    damaged = bytearray(sealed)
    damaged[-5] ^= 0x01
    with pytest.raises(AgeError):
        decrypt_bytes(bytes(damaged), "right one")
    with pytest.raises(AgeError):
        decrypt_bytes(sealed[: len(sealed) // 2], "right one")
    with pytest.raises(AgeError):
        decrypt_bytes(b"not age at all\n", "right one")


def test_nothing_is_encrypted_without_a_passphrase() -> None:
    with pytest.raises(AgeError):
        encrypt_bytes(b"anything", "")
