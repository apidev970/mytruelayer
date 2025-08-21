import json
import uuid
import os
from truelayer_signing import sign_with_pem
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# TrueLayer config from environment variables
KID = os.getenv('TL_KID')
PRIVATE_KEY_PATH = os.getenv('TL_PRIVATE_KEY_PATH', 'ec512-private-key-pkcs8.pem')
ACCESS_TOKEN = os.getenv('TL_ACCESS_TOKEN')

if not all([KID, ACCESS_TOKEN]):
    raise ValueError("Missing required environment variables. Please check your .env file.")

# Load PEM contents into memory
with open(PRIVATE_KEY_PATH, "r") as f:
    PRIVATE_KEY = f.read()

# Example payment request body
body_dict = {
    "amount_in_minor": 2500,
    "currency": "GBP",
    "payment_method": {
        "type": "bank_transfer",
        "provider_selection": {
            "type": "user_selected",
            "filter": {
                "countries": ["GB"],
                "release_channel": "general_availability",
                "provider_ids": ["mock-payments-gb-redirect"]
            }
        },
        "beneficiary": {
            "type": "merchant_account",
            "merchant_account_id": KID
        }
    },
    "user": {
        "id": str(uuid.uuid4()),
        "name": "John Doe",
        "email": "john.doe@example.com",
        "phone": "+447123456789"
    }
}
body = json.dumps(body_dict, indent=2)

# Generate a test Idempotency-Key using UUID4
idempotency_key = str(uuid.uuid4())

# Build the signature for payment creation
signature = (
    sign_with_pem(KID, PRIVATE_KEY)
    .set_method("POST")
    .set_path("/v3/payments")
    .set_body(body)
    .add_header("Content-Type", "application/json")
    .add_header("Idempotency-Key", idempotency_key)
    .sign()
)

# Create headers dictionary for easy copying to Postman
headers = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Tl-Signature": signature,
    "Content-Type": "application/json",
    "Idempotency-Key": idempotency_key
}

print("\n=== TrueLayer API Request Details ===\n")
print("URL:")
print("https://api.truelayer-sandbox.com/v3/payments")
print("\nMethod: POST")

print("\nHeaders (copy these to Postman):")
for key, value in headers.items():
    print(f"{key}: {value}")

print("\nRequest Body (copy this to Postman):")
print(body)

print("\nCurl Command (for testing):")
curl_command = f"""curl -X POST https://api.truelayer-sandbox.com/v3/payments \\
  -H "Authorization: Bearer {ACCESS_TOKEN}" \\
  -H "Tl-Signature: {signature}" \\
  -H "Content-Type: application/json" \\
  -H "Idempotency-Key: {idempotency_key}" \\
  -d '{body.replace(chr(10), "")}'"""
print(curl_command)