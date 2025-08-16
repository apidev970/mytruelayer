import json
from truelayer_signing import sign_with_pem

KID = "598fb0ad-1e8a-4993-ae3c-312937072e25"
PRIVATE_KEY_PATH = r"C:\Users\IT ORiON\ec512-private-key-pkcs8.pem"

# Load PEM contents into memory
with open(PRIVATE_KEY_PATH, "r") as f:
    PRIVATE_KEY = f.read()

# Example request body
body_dict = {
    "amount_in_minor": 1234,
    "currency": "GBP",
    "payment_method": {
        "type": "bank_transfer",
        "provider_id": "mock-payments-gb-redirect",
        "beneficiary": {
            "type": "merchant_account",
            "merchant_account_id": KID
        }
    }
}
body = json.dumps(body_dict)

# Build the signature
signature = (
    sign_with_pem(KID, PRIVATE_KEY)
    .set_method("POST")
    .set_path("/v3/payments")
    .set_body(body)
    .sign()
)

print("Generated signature:\n")
print(signature)
