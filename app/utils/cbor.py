from collections.abc import Mapping, Sequence
from dataclasses import fields, is_dataclass

# As part of the migration to fido2 v2+ the dataclasses now present as JSON mapping objects
# to fido2's cbor classes (due to removal of features.webauthn_json_mapping)

# In plain English, that means fields which are `bytes` (e.g. the credential ID) are turned
# into base64 strings before being cbor-ed when you call fido2.cbor.encode(...).
# We could edit the JS, or be consistent in what wegive to the browser as before.


def _camel_case(name):
    first, *rest = name.split("_")
    return first + "".join(part.title() for part in rest)


def to_raw_cbor_encodable(value):
    if is_dataclass(value):
        result = {}
        for field in fields(value):
            field_value = getattr(value, field.name)
            if field_value is not None:
                key = field.metadata.get("name") or _camel_case(field.name)
                result[key] = to_raw_cbor_encodable(field_value)
        return result

    if isinstance(value, Mapping):
        return {key: to_raw_cbor_encodable(item) for key, item in value.items() if item is not None}

    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray, memoryview)):
        return [to_raw_cbor_encodable(item) for item in value]

    return value
