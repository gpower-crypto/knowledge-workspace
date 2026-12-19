"""Pure encryption/scope contract checks, no external provider network."""
import pytest
from dataclasses import replace
from cryptography.fernet import Fernet
from server import drive_runtime
from server.drive import DriveError

def test_encrypted_token_binding(monkeypatch):
    monkeypatch.setattr(drive_runtime,"settings",replace(drive_runtime.settings,credential_key=Fernet.generate_key().decode()))
    plaintext={"tenant":"t","principal":"reader","permission":"p","refresh":"synthetic-secret"}
    sealed=drive_runtime.encrypt_record(plaintext)
    assert b"synthetic-secret" not in sealed
    assert drive_runtime.decrypt_record(sealed)==plaintext
    monkeypatch.setattr(drive_runtime,"one",lambda *args,**kwargs:{"permission_id":"p","ciphertext":sealed})
    assert drive_runtime.get_credential(None,"t","reader")==plaintext
    with pytest.raises(DriveError,match="CREDENTIAL_BINDING"): drive_runtime.get_credential(None,"t","indexer")
    with pytest.raises(DriveError): drive_runtime.decrypt_record(b"invalid")
