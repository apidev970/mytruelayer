import os
import requests
import json
from dotenv import load_dotenv
from truelayer_signing import sign_with_pem
import uuid
from storage import Storage

# Load environment variables
load_dotenv()

class PaymentList:
    def __init__(self):
        self.kid = os.getenv('TL_KID')
        self.private_key_path = os.getenv('TL_PRIVATE_KEY_PATH', 'ec512-private-key-pkcs8.pem')
        self.access_token = os.getenv('TL_ACCESS_TOKEN')
        
        if not all([self.kid, self.access_token]):
            raise ValueError("Missing required environment variables")
            
        # Load private key
        with open(self.private_key_path, "r") as f:
            self.private_key = f.read()
            
        # Initialize storage
        self.storage = Storage()

    def _make_request(self, path, params=None, method="GET", body=None):
        """Make a signed request to TrueLayer API"""
        idempotency_key = str(uuid.uuid4())
        
        # Build query string if params exist
        query_string = ""
        if params:
            query_string = "?" + "&".join([f"{k}={v}" for k, v in params.items()])
            
        # Full path with query string
        full_path = path + query_string
        
        # Convert body to JSON string if provided
        body_str = json.dumps(body) if body else ""
        
        # Generate signature
        signer = (
            sign_with_pem(self.kid, self.private_key)
            .set_method(method)
            .set_path(full_path)  # Include query string in signature
            .add_header("Content-Type", "application/json")
            .add_header("Idempotency-Key", idempotency_key)
        )
        
        # Add body to signature if present
        if body_str:
            signer.set_body(body_str)
            
        signature = signer.sign()
        
        # Prepare headers
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Tl-Signature": signature,
            "Content-Type": "application/json",
            "Idempotency-Key": idempotency_key
        }
        
        # Send request
        url = f"https://api.truelayer-sandbox.com{full_path}"
        if method == "GET":
            response = requests.get(url, headers=headers)
        elif method == "POST":
            response = requests.post(url, headers=headers, data=body_str)
        
        return response

    def get_single_payment(self, payment_id):
        """Get a single payment by ID"""
        try:
            # Try direct payment endpoint
            response = self._make_request(f"/v3/payments/{payment_id}")
            print(f"\nSingle Payment Response Status: {response.status_code}")
            print(f"Single Payment Response Headers: {response.headers}")
            print(f"Single Payment Response Body: {response.text}")
            return response.json() if response.status_code == 200 else None
        except Exception as e:
            print(f"Error getting single payment: {e}")
            return None

    def get_payments(self):
        """Get list of all payments"""
        try:
            # Get stored payment IDs
            payment_ids = self.storage.get_payment_ids()
            print(f"\nStored payment IDs: {payment_ids}")
            
            all_payments = []
            for payment_id in payment_ids:
                payment = self.get_single_payment(payment_id)
                if payment:
                    all_payments.append(payment)
                    print(f"\nFetched payment: {payment}")
            
            if all_payments:
                return {"items": all_payments}, 200
            
            print("\nNo payments found in storage")
            return {"items": []}, 200
            
        except requests.RequestException as e:
            print(f"Request Error: {e}")
            return {"error": f"Request failed: {str(e)}"}, 500
        except Exception as e:
            print(f"General Error: {e}")
            return {"error": f"Unexpected error: {str(e)}"}, 500

    def start_authorization_flow(self, payment_id):
        """Start the payment authorization flow"""
        try:
            # Get payment details first
            response = self._make_request(f"/v3/payments/{payment_id}")
            print(f"\nPayment Details Response: {response.text}")
            
            if response.status_code == 200:
                payment_data = response.json()
                
                # Get resource token from storage
                resource_token = self.storage.get_resource_token(payment_id)
                if not resource_token:
                    return {"error": "No resource token found for this payment. Please create a new payment."}, 400
                
                # Generate HPP link with resource_token
                hpp_link = (
                    f"https://payment.truelayer-sandbox.com/payments#"
                    f"payment_id={payment_id}&"
                    f"resource_token={resource_token}&"
                    f"return_uri=https://console.truelayer.com/redirect-page"
                )
                print(f"\nGenerated HPP link: {hpp_link}")
                
                # Return the HPP link for redirection
                return {
                    "authorization_flow": {
                        "actions": {
                            "next": {
                                "type": "redirect",
                                "uri": hpp_link
                            }
                        }
                    }
                }, 200
            
            return {"error": "Payment not found"}, 404
            
        except Exception as e:
            print(f"Authorization error: {str(e)}")
            return {"error": str(e)}, 500

    def submit_provider_selection(self, payment_id, provider_id, scheme_id):
        """Generate Hosted Payment Page link"""
        try:
            print(f"\nGenerating HPP link for payment {payment_id}")
            
            # Get current payment status and authorization flow
            payment_response = self._make_request(f"/v3/payments/{payment_id}")
            if payment_response.status_code != 200:
                return {"error": "Failed to get payment status"}, payment_response.status_code
                
            payment_data = payment_response.json()
            print(f"\nCurrent payment status: {payment_data.get('status')}")
            
            # Start authorization flow to get resource_token
            auth_flow_response = self._make_request(
                f"/v3/payments/{payment_id}/authorization-flow",
                method="POST",
                body={
                    "provider_selection": {},
                    "redirect": {
                        "return_uri": "https://console.truelayer.com/redirect-page"
                    }
                }
            )
            print(f"\nAuth Flow Response: {auth_flow_response.text}")
            
            if auth_flow_response.status_code not in [200, 201]:
                return {"error": "Failed to start authorization flow", "details": auth_flow_response.text}, auth_flow_response.status_code
            
            auth_data = auth_flow_response.json()
            resource_token = auth_data.get('resource_token')
            
            if not resource_token:
                return {"error": "No resource token found in response"}, 400
            
            # Generate HPP link with resource_token
            hpp_link = (
                f"https://payment.truelayer-sandbox.com/payments#"
                f"payment_id={payment_id}&"
                f"resource_token={resource_token}&"
                f"return_uri=https://console.truelayer.com/redirect-page"
            )
            print(f"\nGenerated HPP link: {hpp_link}")
            
            # Return the HPP link for redirection
            return {
                "redirect_url": hpp_link,
                "message": "Please use this link to complete the payment authorization at the bank"
            }, 200
            print(f"\nProvider Selection Response: {provider_response.text}")
            
            if provider_response.status_code not in [200, 201]:
                return {"error": "Failed to submit provider selection", "details": provider_response.text}, provider_response.status_code
                
            provider_data = provider_response.json()
            
            # Get the final redirect URI
            print("\nGetting final redirect URI...")
            redirect_response = self._make_request(
                f"/v3/payments/{payment_id}/authorization-flow",
                method="POST",
                body={
                    "redirect": {
                        "return_uri": "https://console.truelayer.com/redirect-page"
                    }
                }
            )
            print(f"\nRedirect Response: {redirect_response.text}")
            
            if redirect_response.status_code not in [200, 201]:
                return {"error": "Failed to get redirect URI", "details": redirect_response.text}, redirect_response.status_code
                
            redirect_data = redirect_response.json()
            next_action = redirect_data.get('authorization_flow', {}).get('actions', {}).get('next', {})
            
            # Check for redirect action
            if next_action.get('type') == 'redirect' and next_action.get('uri'):
                print(f"\nGot redirect URI: {next_action['uri']}")
                return redirect_data, redirect_response.status_code
                
            # If we got something else, return the full response
            return redirect_data, redirect_response.status_code
                    
            if response.status_code in [200, 201]:
                return response.json(), response.status_code
                
            return {"error": "Failed to submit provider selection", "details": response.text}, response.status_code
            print(f"\nProvider Selection Response: {response.text}")
            print(f"Response Status: {response.status_code}")
            print(f"Response Headers: {response.headers}")
            
            if response.status_code in [200, 201]:
                data = response.json()
                print(f"\nProvider Selection Success: {data}")
                return data, response.status_code
            
            error_msg = f"Failed to submit provider selection (Status: {response.status_code})"
            if response.text:
                error_msg += f"\nDetails: {response.text}"
            return {"error": error_msg}, response.status_code
            
        except Exception as e:
            print(f"Provider selection error: {str(e)}")
            return {"error": str(e)}, 500

    def get_authorization_link(self, payment_id):
        """Get hosted payment page link for a payment"""
        try:
            # Get payment details first
            response = self._make_request(f"/v3/payments/{payment_id}")
            print(f"\nPayment Details Response: {response.text}")
            
            if response.status_code == 200:
                payment_data = response.json()
                
                # Start authorization flow
                auth_response = self._make_request(
                    f"/v3/payments/{payment_id}/authorization-flow",
                    method="POST",
                    body={
                        "provider_selection": {
                            "type": "user_selected",
                            "filter": {
                                "countries": ["GB"],
                                "release_channel": "general_availability",
                                "provider_ids": ["mock-payments-gb-redirect"]
                            }
                        },
                        "redirect": {
                            "return_uri": "https://console.truelayer.com/redirect-page"
                        }
                    }
                )
                print(f"\nAuth Flow Response: {auth_response.text}")
                
                if auth_response.status_code in [200, 201]:
                    auth_data = auth_response.json()
                    
                    # If we need to select a provider
                    if auth_data.get('authorization_flow', {}).get('actions', {}).get('next', {}).get('type') == 'provider_selection':
                        # Submit provider selection
                        # Submit provider selection with the correct format
                        provider_response = self._make_request(
                            f"/v3/payments/{payment_id}/provider-selection",
                            method="POST",
                            body={
                                "provider": {
                                    "id": "mock-payments-gb-redirect",
                                    "scheme_id": "faster_payments_service"
                                }
                            }
                        )
                        print(f"\nProvider Selection Response: {provider_response.text}")
                        
                        if provider_response.status_code in [200, 201]:
                            provider_data = provider_response.json()
                            # Check if we got a redirect URI
                            next_action = provider_data.get('authorization_flow', {}).get('actions', {}).get('next', {})
                            if next_action.get('type') == 'redirect' and next_action.get('uri'):
                                # Start monitoring this payment (it will transition through states)
                                self.monitor_payment_status(payment_id)
                                return {
                                    "authorization_link": next_action['uri'],
                                    "payment": payment_data
                                }, 200
                            elif next_action.get('type') == 'wait':
                                return {"error": "Payment is being processed. Please wait."}, 202
                            else:
                                print(f"Unexpected next action: {next_action}")
                                return {"error": f"Unexpected next action type: {next_action.get('type')}"}, 400
                            
                    return {"error": "Could not get authorization URI"}, 400
                    
                return {"error": "Failed to start authorization flow", "details": auth_response.text}, auth_response.status_code
            
            return {"error": "Payment not found"}, 404
            
        except Exception as e:
            print(f"Authorization error: {str(e)}")
            return {"error": str(e)}, 500
        except Exception as e:
            return {"error": str(e)}, 500

    def monitor_payment_status(self, payment_id):
        """Monitor payment status transitions"""
        try:
            # Get current payment status
            response = self._make_request(f"/v3/payments/{payment_id}")
            if response.status_code == 200:
                payment_data = response.json()
                current_status = payment_data.get('status')
                print(f"\nPayment {payment_id} Status: {current_status}")
                
                # Print additional details based on status
                if current_status == 'failed':
                    print(f"Failure Reason: {payment_data.get('failure_reason')}")
                    print(f"Failed At: {payment_data.get('failed_at')}")
                elif current_status == 'executed':
                    print(f"Executed At: {payment_data.get('executed_at')}")
                elif current_status == 'settled':
                    print(f"Settled At: {payment_data.get('settled_at')}")
                
                return current_status
            return None
        except Exception as e:
            print(f"Error monitoring payment: {str(e)}")
            return None

    def get_payment_details(self, payment_id):
        """Get details of a specific payment"""
        try:
            # Generate Idempotency-Key
            idempotency_key = str(uuid.uuid4())
            
            # Generate signature for GET request
            signature = (
                sign_with_pem(self.kid, self.private_key)
                .set_method("GET")
                .set_path(f"/v3/payments/{payment_id}")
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
            response = requests.get(
                f"https://api.truelayer-sandbox.com/v3/payments/{payment_id}",
                headers=headers
            )
            
            return response.json(), response.status_code
            
        except Exception as e:
            return {"error": str(e)}, 500
