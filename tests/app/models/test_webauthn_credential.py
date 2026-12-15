import base64

import pytest
from fido2 import cbor
from fido2.cose import ES256
from fido2.webauthn import Aaguid, AttestationObject

from app.models.webauthn_credential import RegistrationError, WebAuthnCredential

# noqa adapted from https://github.com/duo-labs/py_webauthn/blob/90e3d97e0182899a35a70fc510280b4082cce19b/tests/test_webauthn.py#L14-L24
SESSION_STATE = {"challenge": "bPzpX3hHQtsp9evyKYkaZtVc9UN07PUdJ22vZUdDp94", "user_verification": "discouraged"}
CLIENT_DATA_JSON = b'{"type": "webauthn.create", "clientExtensions": {}, "challenge": "bPzpX3hHQtsp9evyKYkaZtVc9UN07PUdJ22vZUdDp94", "origin": "https://webauthn.io"}'  # noqa

# had to use the cbor2 library to re-encode the attestationObject due to implementation differences
ATTESTATION_OBJECT = base64.b64decode(
    b"o2NmbXRoZmlkby11MmZnYXR0U3RtdKJjc2lnWEgwRgIhAI1qbvWibQos/t3zsTU05IXw1Ek3SDApATok09uc4UBwAiEAv0fB/lgb5Ot3zJ691Vje6iQLAtLhJDiA8zDxaGjcE3hjeDVjgVkCUzCCAk8wggE3oAMCAQICBDxoKU0wDQYJKoZIhvcNAQELBQAwLjEsMCoGA1UEAxMjWXViaWNvIFUyRiBSb290IENBIFNlcmlhbCA0NTcyMDA2MzEwIBcNMTQwODAxMDAwMDAwWhgPMjA1MDA5MDQwMDAwMDBaMDExLzAtBgNVBAMMJll1YmljbyBVMkYgRUUgU2VyaWFsIDIzOTI1NzM0ODExMTE3OTAxMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEvd9nk9t3lMNQMXHtLE1FStlzZnUaSLql2fm1ajoggXlrTt8rzXuSehSTEPvEaEdv/FeSqX22L6Aoa8ajIAIOY6M7MDkwIgYJKwYBBAGCxAoCBBUxLjMuNi4xLjQuMS40MTQ4Mi4xLjUwEwYLKwYBBAGC5RwCAQEEBAMCBSAwDQYJKoZIhvcNAQELBQADggEBAKrADVEJfuwVpIazebzEg0D4Z9OXLs5qZ/ukcONgxkRZ8K04QtP/CB5x6olTlxsj+SXArQDCRzEYUgbws6kZKfuRt2a1P+EzUiqDWLjRILSr+3/o7yR7ZP/GpiFKwdm+czb94POoGD+TS1IYdfXj94mAr5cKWx4EKjh210uovu/pLdLjc8xkQciUrXzZpPR9rT2k/q9HkZhHU+NaCJzky+PTyDbq0KKnzqVhWtfkSBCGw3ezZkTS+5lrvOKbIa24lfeTgu7FST5OwTPCFn8HcfWZMXMSD/KNU+iBqJdAwTLPPDRoLLvPTl29weCAIh+HUpmBQd0UltcPOrA/LFvAf61oYXV0aERhdGFYwnSm6pITyZwvdLIkkrMgz0AmKpTBqVCgOX8pJQtghB7wQQAAAAAAAAAAAAAAAAAAAAAAAAAAAECKU1ppjl9gmhHWyDkgHsUvZmhr6oF3/lD3llzLE2SaOSgOGIsIuAQqgp8JQSUu3r/oOaP8RS44dlQjrH+ALfYtpAECAyYhWCAxnqAfESXOYjKUc2WACuXZ3ch0JHxV0VFrrTyjyjIHXCJYIFnx8H87L4bApR4M+hPcV+fHehEOeW+KCyd0H+WGY8s6"  # noqa
)

# manually adapted by working out which character in the encoded CBOR corresponds to the public key algorithm ID
UNSUPPORTED_ATTESTATION_OBJECT = base64.b64decode(
    b"o2NmbXRoZmlkby11MmZnYXR0U3RtdKJjc2lnWEgwRgIhAI1qbvWibQos/t3zsTU05IXw1Ek3SDApATok09uc4UBwAiEAv0fB/lgb5Ot3zJ691Vje6iQLAtLhJDiA8zDxaGjcE3hjeDVjgVkCUzCCAk8wggE3oAMCAQICBDxoKU0wDQYJKoZIhvcNAQELBQAwLjEsMCoGA1UEAxMjWXViaWNvIFUyRiBSb290IENBIFNlcmlhbCA0NTcyMDA2MzEwIBcNMTQwODAxMDAwMDAwWhgPMjA1MDA5MDQwMDAwMDBaMDExLzAtBgNVBAMMJll1YmljbyBVMkYgRUUgU2VyaWFsIDIzOTI1NzM0ODExMTE3OTAxMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEvd9nk9t3lMNQMXHtLE1FStlzZnUaSLql2fm1ajoggXlrTt8rzXuSehSTEPvEaEdv/FeSqX22L6Aoa8ajIAIOY6M7MDkwIgYJKwYBBAGCxAoCBBUxLjMuNi4xLjQuMS40MTQ4Mi4xLjUwEwYLKwYBBAGC5RwCAQEEBAMCBSAwDQYJKoZIhvcNAQELBQADggEBAKrADVEJfuwVpIazebzEg0D4Z9OXLs5qZ/ukcONgxkRZ8K04QtP/CB5x6olTlxsj+SXArQDCRzEYUgbws6kZKfuRt2a1P+EzUiqDWLjRILSr+3/o7yR7ZP/GpiFKwdm+czb94POoGD+TS1IYdfXj94mAr5cKWx4EKjh210uovu/pLdLjc8xkQciUrXzZpPR9rT2k/q9HkZhHU+NaCJzky+PTyDbq0KKnzqVhWtfkSBCGw3ezZkTS+5lrvOKbIa24lfeTgu7FST5OwTPCFn8HcfWZMXMSD/KNU+iBqJdAwTLPPDRoLLvPTl29weCAIh+HUpmBQd0UltcPOrA/LFvAf61oYXV0aERhdGFYwnSm6pITyZwvdLIkkrMgz0AmKpTBqVCgOX8pJQtghB7wQQAAAAAAAAAAAAAAAAAAAAAAAAAAAECKU1ppjl9gmhHWyDkgHsUvZmhr6oF3/lD3llzLE2SaOSgOGIsIuAQqgp8JQSUu3r/oOaP8RS44dlQjrH+ALfYtpAECAyUhWCAxnqAfESXOYjKUc2WACuXZ3ch0JHxV0VFrrTyjyjIHXCJYIFnx8H87L4bApR4M+hPcV+fHehEOeW+KCyd0H+WGY8s6"  # noqa
)


def _registration_response(attestation_object=ATTESTATION_OBJECT):
    credential_data = AttestationObject(attestation_object).auth_data.credential_data
    return {
        "rawId": credential_data.credential_id,
        "clientDataJSON": CLIENT_DATA_JSON,
        "attestationObject": attestation_object,
    }


def test_from_registration_verifies_response(webauthn_dev_server):
    registration_response = _registration_response()

    credential = WebAuthnCredential.from_registration(SESSION_STATE, registration_response)
    assert credential.name == "Unnamed key"
    assert credential.registration_response == base64.b64encode(cbor.encode(registration_response)).decode("utf-8")

    credential_data = credential.to_attested_credential_data()
    assert type(credential_data.credential_id) is bytes
    assert type(credential_data.aaguid) is Aaguid
    assert isinstance(credential_data.aaguid, bytes)
    assert credential_data.public_key[3] == ES256.ALGORITHM


def test_from_registration_uses_attested_credential_id_when_raw_id_is_missing(webauthn_dev_server):
    registration_response = _registration_response()
    registration_response.pop("rawId")

    credential = WebAuthnCredential.from_registration(SESSION_STATE, registration_response)

    expected_credential_id = AttestationObject(ATTESTATION_OBJECT).auth_data.credential_data.credential_id
    assert credential.to_attested_credential_data().credential_id == expected_credential_id
    stored_response = cbor.decode(base64.b64decode(credential.registration_response))
    assert stored_response["rawId"] == expected_credential_id


def test_from_registration_rejects_raw_id_mismatch(webauthn_dev_server):
    registration_response = _registration_response()
    registration_response["rawId"] = b"unexpected"

    with pytest.raises(RegistrationError, match="Credential ID does not match attestation data"):
        WebAuthnCredential.from_registration(SESSION_STATE, registration_response)


def test_from_registration_encodes_as_unicode(webauthn_dev_server):
    registration_response = _registration_response()

    credential = WebAuthnCredential.from_registration(SESSION_STATE, registration_response)

    serialized_credential = credential.serialize()

    assert type(serialized_credential["credential_data"]) is str
    assert type(serialized_credential["registration_response"]) is str


def test_from_registration_handles_library_errors():
    registration_response = _registration_response()

    with pytest.raises(RegistrationError) as exc_info:
        WebAuthnCredential.from_registration(SESSION_STATE, registration_response)

    assert "Invalid origin" in str(exc_info.value)


def test_from_registration_rejects_unoffered_algorithms(webauthn_dev_server):
    registration_response = _registration_response(UNSUPPORTED_ATTESTATION_OBJECT)

    with pytest.raises(RegistrationError) as exc_info:
        WebAuthnCredential.from_registration(SESSION_STATE, registration_response)

    assert "Credential algorithm was not offered for registration" in str(exc_info.value)
