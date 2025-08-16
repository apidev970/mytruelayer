from flask import Flask, request
from truelayer_signing import sign_with_pem
import requests, json

app = Flask(__name__)

# TrueLayer config
KID = "598fb0ad-1e8a-4993-ae3c-312937072e25"
PRIVATE_KEY_PATH = r"C:\Users\IT ORiON\ec512-private-key-pkcs8.pem"
ACCESS_TOKEN = "eyJhbGciOiJSUzI1NiIsImtpZCI6IjE0NTk4OUIwNTdDOUMzMzg0MDc4MDBBOEJBNkNCOUZFQjMzRTk1MTBSUzI1NiIsIng1dCI6IkZGbUpzRmZKd3poQWVBQ291bXk1X3JNLWxSQSIsInR5cCI6ImF0K2p3dCJ9.eyJpc3MiOiJodHRwczovL2F1dGgudHJ1ZWxheWVyLXNhbmRib3guY29tIiwibmJmIjoxNzU1MzY4Mzc5LCJpYXQiOjE3NTUzNjgzNzksImV4cCI6MTc1NTM3MTk3OSwiYXVkIjoicGF5bWVudHNfYXBpIiwic2NvcGUiOlsicGF5bWVudHMiXSwiY2xpZW50X2lkIjoic2FuZGJveC1yZW50YWxpbnRlZ3JhdGlvbi03YjE3OTkiLCJqdGkiOiI2MzAyMTM1Njg0NDQwQjVENEM2RDcyNDAzQUM4MUJEMCJ9.GxpECGivSdQ4OxrHyRZTPaQNiVOKAtg8r3gV_6UsgfdB1eRut7f5afumA04bNqQKroyMAKrWMfr3LnZrBu0ifgsJ3jZ6DEcYjXBfWkRK5QACn_0IkFlUphXw_IlmXTiEu-etInfiQMizDNGMoZOS6L5xhI5EBvUeGU71zJisMLOBMJxMovTBPS77pNGROSyZwG_tdBciTuWouxoUI5XarFl-1g0vPuX49m55e9JH1fezD7pXqr2IqfHrKRdPrNrewYXeq7jZo3_8nMzMxE_6SPt7quwFHlVMyOtY0W2o1luSS0WJHNPoiI5fv5XFYiXgN4Mpxa2yPK_wzL-XxGmsMQ"

# Load private key contents once at startup
with open(PRIVATE_KEY_PATH, "r") as f:
    PRIVATE_KEY = f.read()


@app.route('/create-payment', methods=['POST'])
def create_payment():
    if request.is_json:
        data = request.get_json(force=True)
    else:
        data = request.form.to_dict()

    # Extract values (defaults if missing)
    amount = int(data.get("amount_in_minor", 100))
    currency = data.get("currency", "GBP")
    provider_id = data.get("provider_id", "mock-payments-gb-redirect")
    merchant_account_id = "598fb0ad-1e8a-4993-ae3c-312937072e25"

    # Build payment request body
    body_dict = {
        "amount_in_minor": amount,
        "currency": currency,
        "payment_method": {
            "type": "bank_transfer",
            "provider_id": provider_id,
            "beneficiary": {
                "type": "merchant_account",
                "merchant_account_id": merchant_account_id
            }
        }
    }

    body = json.dumps(body_dict)

    # TrueLayer signing
    tl_signature = (
        sign_with_pem(KID, PRIVATE_KEY)
        .set_method("POST")
        .set_path("/v3/payments")
        .set_body(body)
        .sign()
    )

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Tl-Signature": tl_signature,
        "Content-Type": "application/json",
        "X-Forwarded-For": data.get("end_user_ip", "203.0.113.10"),
        "X-Device-User-Agent": data.get("user_agent", "Mozilla/5.0"),
        "Idempotency-Key": data.get("idempotency_key", str(uuid.uuid4()))
    }

    # Send to TrueLayer Payments API
    resp = requests.post(
        "https://api.truelayer-sandbox.com/v3/payments",
        headers=headers,
        data=body
    )

    return (resp.text or "No Content", resp.status_code)


if __name__ == "__main__":
    app.run(debug=True)
