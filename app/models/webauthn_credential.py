import base64

from fido2 import cbor
from fido2.cose import UnsupportedKey
from fido2.webauthn import (
    AttestationObject,
    AttestedCredentialData,
    AuthenticatorAttestationResponse,
    CollectedClientData,
    RegistrationResponse,
)
from flask import current_app

from app.models import JSONModel, ModelList
from app.notify_client.user_api_client import user_api_client


class RegistrationError(Exception):
    pass


class WebAuthnCredential(JSONModel):
    ALLOWED_PROPERTIES = {
        "id",
        "name",
        "credential_data",  # base64-encoded CBOR AttestedCredentialData (AAGUID, credential ID, and COSE public key)
        "registration_response",  # base64-encoded CBOR registration response, retained for API auditing
        "created_at",
        "updated_at",
        "logged_in_at",
    }

    __sort_attribute__ = "name"

    @classmethod
    def from_registration(cls, state, response):
        server = current_app.webauthn_server

        try:
            attestation_object = AttestationObject(response["attestationObject"])
            credential_data = attestation_object.auth_data.credential_data
            if credential_data is None:
                raise ValueError("Missing credential data in registration response.")

            raw_id = credential_data.credential_id
            if response.get("rawId", raw_id) != raw_id:
                raise ValueError("Credential ID does not match attestation data.")

            registration_response = RegistrationResponse(
                raw_id=raw_id,
                response=AuthenticatorAttestationResponse(
                    client_data=CollectedClientData(response["clientDataJSON"]),
                    attestation_object=attestation_object,
                ),
            )
            auth_data = server.register_complete(
                state,
                registration_response,
            )
        except ValueError as e:
            raise RegistrationError(e)

        if isinstance(auth_data.credential_data.public_key, UnsupportedKey):
            raise RegistrationError("Encryption algorithm not supported")

        return cls(
            {
                "name": "Unnamed key",
                "credential_data": base64.b64encode(
                    cbor.encode(auth_data.credential_data),
                ).decode("utf-8"),
                "registration_response": base64.b64encode(
                    cbor.encode({**response, "rawId": raw_id}),
                ).decode("utf-8"),
            }
        )

    @classmethod
    def create(cls, credential):
        return cls(credential)

    def to_attested_credential_data(self):
        """Decode the stored base64 CBOR into an AttestedCredentialData object."""
        return AttestedCredentialData(cbor.decode(base64.b64decode(self.credential_data.encode())))

    def serialize(self):
        return {
            "name": self.name,
            "credential_data": self.credential_data,
            "registration_response": self.registration_response,
        }


class WebAuthnCredentials(ModelList):
    model = WebAuthnCredential
    client_method = user_api_client.get_webauthn_credentials_for_user

    @property
    def as_attested_credential_data(self) -> list[AttestedCredentialData]:
        """Return the credentials as AttestedCredentialData objects for fido2."""
        return [credential.to_attested_credential_data() for credential in self]

    def by_id(self, key_id):
        return next((key for key in self if key.id == key_id), None)
