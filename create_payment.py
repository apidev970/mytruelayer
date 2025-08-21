import json
import uuid
from truelayer_signing import sign_with_pem
import requests
import os
from dotenv import load_dotenv
from storage import Storage

# Load environment variables
load_dotenv()

class PaymentManager:
    def __init__(self):
        self.kid = os.getenv('TL_KID')
        self.private_key_path = os.getenv('TL_PRIVATE_KEY_PATH', 'ec512-private-key-pkcs8.pem')
        self.access_token = os.getenv('TL_ACCESS_TOKEN')
        self.merchant_account_id = os.getenv('TL_MERCHANT_ACCOUNT_ID')
        
        if not all([self.kid, self.access_token, self.merchant_account_id]):
            raise ValueError("Missing required environment variables")
            
        # Load private key
        with open(self.private_key_path, "r") as f:
            self.private_key = f.read()
            
        # Initialize storage
        self.storage = Storage()

    def create_payment(self, user_data):
        """Create a payment with user data from the form"""
        try:
            # Generate UUID for user
            user_id = str(uuid.uuid4())
            
            # Build payment request body
            body_dict = {
                "amount_in_minor": int(user_data['amount_in_minor']),
                "currency": user_data.get('currency', 'GBP'),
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
                        "merchant_account_id": self.merchant_account_id
                    }
                },
                "user": {
                    "id": user_id,
                    "name": user_data['name'],
                    "email": user_data['email'],
                    "phone": user_data['phone']
                }
            }
            
            body = json.dumps(body_dict, indent=2)
            idempotency_key = str(uuid.uuid4())
            
            # Generate signature
            signature = (
                sign_with_pem(self.kid, self.private_key)
                .set_method("POST")
                .set_path("/v3/payments")
                .set_body(body)
                .add_header("Content-Type", "application/json")
                .add_header("Idempotency-Key", idempotency_key)
                .sign()
            )
            
            # Prepare headers
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Tl-Signature": signature,
                "Content-Type": "application/json",
                "Idempotency-Key": idempotency_key
            }
            
            # Send request
            response = requests.post(
                "https://api.truelayer-sandbox.com/v3/payments",
                headers=headers,
                data=body
            )
            
            # Store resource token if available
            if response.status_code in [200, 201]:
                response_data = response.json()
                if 'id' in response_data:
                    payment_id = response_data['id']
                    resource_token = response_data.get('resource_token')
                    print(f"\nStoring payment data:")
                    print(f"Payment ID: {payment_id}")
                    print(f"Resource Token: {resource_token}")
                    self.storage.add_payment(payment_id, resource_token)
            
            return response.json(), response.status_code
            
        except Exception as e:
            return {"error": str(e)}, 500
