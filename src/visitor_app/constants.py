OPTIONAL_FIELDS = frozenset({"mobile", "company", "email", "photograph", "identity_document", "vehicle", "carried_items"})
TEXT_FIELDS = frozenset({"mobile", "company", "email", "vehicle", "carried_items"})
MAX_REGISTRATION_FIELDS = 7
PAGE_SIZE = 25
MAX_TRANSLATION_LENGTH = 20000
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
RECEIPT_SALT = "vms.registration.receipt.v1"
DEFAULT_UPLOAD_LIMITS = {"photograph": 2 * 1024 * 1024, "identity_document": 5 * 1024 * 1024,
                         "other_document": MAX_UPLOAD_BYTES}
