# TrueLayer Payment Integration

This project provides a Flask-based API for integrating with TrueLayer's Payment API. It supports creating payments and retrieving payment details.

## Setup

1. Create a virtual environment and activate it:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install flask truelayer_signing requests python-dotenv
```

3. Create a `.env` file with your TrueLayer credentials:
```env
TL_KID="your-kid-here"
TL_PRIVATE_KEY_PATH="ec512-private-key-pkcs8.pem"
TL_ACCESS_TOKEN="your-access-token-here"
TL_MERCHANT_ACCOUNT_ID="your-merchant-account-id-here"
```

4. Place your private key file (ec512-private-key-pkcs8.pem) in the project root.

## API Endpoints

### Create Payment

Creates a new payment request through TrueLayer.

**Endpoint:** `POST /create-payment`

**Request Headers:**
- `Content-Type: application/json`

**Request Body:**
```json
{
    "amount_in_minor": 2500,        // Amount in minor currency units (e.g., pence for GBP)
    "currency": "GBP",              // Currency code
    "provider_id": "mock-payments-gb-redirect",  // Payment provider ID
    "end_user_ip": "192.168.1.1",   // Optional: End user's IP address
    "user_agent": "Mozilla/5.0",     // Optional: End user's browser agent
    "idempotency_key": "unique-key"  // Optional: Custom idempotency key
}
```

**Response Example:**
```json
{
    "id": "be165794-7862-471a-bf55-d391445fa920",
    "user": {
        "id": "a0c32d35-6b71-4207-a7f7-650b7843607b"
    },
    "resource_token": "eyJhbGciOiJSUzUxMiI...",
    "status": "authorization_required"
}
```

### Get Payment Details

Retrieves details of a specific payment.

**Endpoint:** `GET /payment/<payment_id>`

**Parameters:**
- `payment_id`: The ID of the payment to retrieve (from the create payment response)

**Response Example:**
```json
{
    "id": "be165794-7862-471a-bf55-d391445fa920",
    "amount_in_minor": 2500,
    "currency": "GBP",
    "user": {
        "id": "a0c32d35-6b71-4207-a7f7-650b7843607b"
    },
    "payment_method": {
        "type": "bank_transfer",
        "beneficiary": {
            "type": "merchant_account",
            "merchant_account_id": "eccf724b-d0b7-6d6a-0005-a6ecf498b5d7"
        },
        "provider_selection": {
            "type": "user_selected",
            "filter": {
                "countries": ["GB"],
                "release_channel": "general_availability",
                "provider_ids": ["mock-payments-gb-redirect"]
            }
        }
    },
    "created_at": "2025-08-21T14:11:30.273999Z",
    "status": "authorization_required"
}
```

## Payment Statuses

Payments can have the following statuses:
- `authorization_required`: Payment needs user authorization
- `authorized`: Payment has been authorized but not yet executed
- `executed`: Payment has been successfully executed
- `failed`: Payment has failed
- `settled`: Payment has been settled

## Error Handling

The API returns standard HTTP status codes:
- 200: Success
- 400: Bad Request (invalid parameters)
- 401: Unauthorized (invalid signature or token)
- 404: Payment not found
- 500: Server error

## Security

This integration uses:
- ECDSA key pairs for request signing
- Environment variables for sensitive configuration
- Idempotency keys for safe retries
- TrueLayer's sandbox environment for testing

## Development Notes

- The project uses TrueLayer's sandbox environment (api.truelayer-sandbox.com)
- For production, update the API URL and use production credentials
- Always use HTTPS in production
- Keep your private key secure and never commit it to version control

## Testing

You can use the included `test_sign.py` script to test signature generation:
```bash
python test_sign.py
```

## Example cURL Requests

Create a payment:
```bash
curl -X POST http://localhost:5000/create-payment \
  -H "Content-Type: application/json" \
  -d '{
    "amount_in_minor": 2500,
    "currency": "GBP",
    "provider_id": "mock-payments-gb-redirect"
  }'
```

Get payment details:
```bash
curl http://localhost:5000/payment/be165794-7862-471a-bf55-d391445fa920
```
