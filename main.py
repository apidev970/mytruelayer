from flask import Flask, request, send_file, render_template, url_for, redirect
from flask_cors import CORS
from truelayer_signing import sign_with_pem
import requests, json, uuid, os
from dotenv import load_dotenv
import markdown2
from create_payment import PaymentManager
from list_payments import PaymentList

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['CORS_HEADERS'] = 'Content-Type'
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)  # Enable CORS for all routes

# Initialize managers
payment_manager = PaymentManager()
payment_lister = PaymentList()  # Renamed to avoid conflict with route name

# HTML template for the documentation
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>TrueLayer Payment Integration</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style type="text/css">
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            max-width: 900px;
            margin: 0 auto;
            padding: 2rem;
            color: #333;
        }}
        pre {{
            background-color: #f6f8fa;
            border-radius: 6px;
            padding: 16px;
            overflow: auto;
        }}
        code {{
            font-family: SFMono-Regular, Consolas, "Liberation Mono", Menlo, monospace;
            font-size: 85%;
            background-color: #f6f8fa;
            padding: 0.2em 0.4em;
            border-radius: 3px;
        }}
        h1, h2 {{
            border-bottom: 1px solid #eaecef;
            padding-bottom: 0.3em;
        }}
        .container {{
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            padding: 2rem;
        }}
    </style>
</head>
<body>
    <div class="container">
        {content}
    </div>
</body>
</html>
"""

# TrueLayer config from environment variables
KID = os.getenv('TL_KID')
PRIVATE_KEY_PATH = os.getenv('TL_PRIVATE_KEY_PATH', 'ec512-private-key-pkcs8.pem')
ACCESS_TOKEN = os.getenv('TL_ACCESS_TOKEN')

if not all([KID, ACCESS_TOKEN]):
    raise ValueError("Missing required environment variables. Please check your .env file.")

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
    merchant_account_id = "eccf724b-d0b7-6d6a-0005-a6ecf498b5d7"

    # Build payment request body
    body_dict = {
        "amount_in_minor": amount,
        "currency": currency,
        "payment_method": {
            "type": "bank_transfer",
            "provider_selection": {
                "type": "user_selected",
                "filter": {
                    "countries": ["GB"],
                    "release_channel": "general_availability",
                    "provider_ids": [provider_id]
                }
            },
            "beneficiary": {
                "type": "merchant_account",
                "merchant_account_id": merchant_account_id
            }
        },
        "user": {
            "id": str(uuid.uuid4()),  # Generate a random UUID for the user
            "name": "John Doe",
            "email": "john.doe@example.com",
            "phone": "+447123456789"
        }
    }

    body = json.dumps(body_dict)

    # Generate Idempotency-Key using UUID4 as recommended
    idempotency_key = data.get("idempotency_key", str(uuid.uuid4()))
    
    # TrueLayer signing - only include required headers
    tl_signature = (
        sign_with_pem(KID, PRIVATE_KEY)
        .set_method("POST")
        .set_path("/v3/payments")
        .set_body(body)
        .add_header("Content-Type", "application/json")
        .add_header("Idempotency-Key", idempotency_key)
        .sign()
    )

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Tl-Signature": tl_signature,
        "Content-Type": "application/json",
        "Idempotency-Key": idempotency_key
    }

    # Send to TrueLayer Payments API
    resp = requests.post(
        "https://api.truelayer-sandbox.com/v3/payments",
        headers=headers,
        data=body
    )

    return (resp.text or "No Content", resp.status_code)


@app.route('/payment/<payment_id>', methods=['GET'])
def get_payment(payment_id):
    """Get payment details by payment ID"""
    
    # Generate Idempotency-Key for the request
    idempotency_key = str(uuid.uuid4())
    
    # Build the signature for GET request
    tl_signature = (
        sign_with_pem(KID, PRIVATE_KEY)
        .set_method("GET")
        .set_path(f"/v3/payments/{payment_id}")
        .add_header("Content-Type", "application/json")
        .add_header("Idempotency-Key", idempotency_key)
        .sign()
    )

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Tl-Signature": tl_signature,
        "Content-Type": "application/json",
        "Idempotency-Key": idempotency_key
    }

    # Send request to TrueLayer API
    resp = requests.get(
        f"https://api.truelayer-sandbox.com/v3/payments/{payment_id}",
        headers=headers
    )

    # Parse and format JSON response
    if resp.status_code == 200:
        return (json.dumps(resp.json(), indent=2), resp.status_code, {'Content-Type': 'application/json'})
    return (resp.text, resp.status_code)


@app.route('/generate-signature', methods=['POST'])
def generate_signature():
    """Generate Tl-Signature for a request"""
    try:
        data = request.get_json(force=True)
        
        # Required fields
        method = data.get('method', 'POST')
        path = data.get('path')
        
        if not path:
            return {"error": "path is required"}, 400
            
        # Generate Idempotency-Key
        idempotency_key = str(uuid.uuid4())
        
        # Start building the signature
        signer = sign_with_pem(KID, PRIVATE_KEY).set_method(method).set_path(path)
        
        # Add headers
        signer.add_header("Content-Type", "application/json")
        signer.add_header("Idempotency-Key", idempotency_key)
        
        # Only add body if provided
        body = data.get('body')
        if body is not None:
            if isinstance(body, dict):
                body = json.dumps(body, indent=2)
            signer.set_body(body)
        
        # Generate signature
        signature = signer.sign()
        
        # Prepare response
        response = {
            "headers": {
                "Authorization": f"Bearer {ACCESS_TOKEN}",
                "Tl-Signature": signature,
                "Content-Type": "application/json",
                "Idempotency-Key": idempotency_key
            },
            "request": {
                "method": method,
                "path": path
            }
        }
        
        # Only include body in response if it was provided
        if body is not None:
            response["request"]["body"] = body
            
        return response
    except Exception as e:
        return {"error": str(e)}, 500


@app.route('/')
def index():
    """Serve the README.md file as a styled HTML page"""
    try:
        with open('README.md', 'r') as f:
            content = f.read()
            # Convert markdown to HTML and apply our template
            html_content = markdown2.markdown(
                content,
                extras=['fenced-code-blocks', 'tables']
            )
            return HTML_TEMPLATE.format(content=html_content)
    except FileNotFoundError:
        return "README.md not found", 404


@app.route('/payment-form', methods=['GET', 'POST'])
def create_payment_form():
    """Handle payment form submission"""
    result = None
    error = False
    
    if request.method == 'POST':
        try:
            # Get form data
            form_data = {
                'name': request.form['name'],
                'email': request.form['email'],
                'phone': request.form['phone'],
                'amount_in_minor': request.form['amount_in_minor'],
                'currency': request.form['currency']
            }
            
            # Create payment
            result, status_code = payment_manager.create_payment(form_data)
            error = status_code >= 400
            
        except Exception as e:
            result = {'error': str(e)}
            error = True
    
    return render_template('payment_form.html', result=result, error=error)


@app.route('/payments')
def payment_list():
    """Display list of all payments"""
    try:
        result, status_code = payment_lister.get_payments()  # Using renamed instance
        if status_code >= 400:
            return render_template('payment_list.html', payments=[], error=result)
        return render_template('payment_list.html', payments=result.get('items', []))
    except Exception as e:
        return render_template('payment_list.html', payments=[], error=str(e))


@app.route('/payments/authorize/<payment_id>')
def authorize_payment(payment_id):
    """Start payment authorization flow"""
    try:
        # Get payment details and start authorization flow
        result, status_code = payment_lister.start_authorization_flow(payment_id)
        if status_code >= 400:
            error_message = result.get('error', 'Unknown error')
            if 'details' in result:
                error_message += f"\nDetails: {result['details']}"
            return render_template('payment_list.html', payments=[], error=error_message)
        
        # Check what action is needed next
        auth_flow = result.get('authorization_flow', {})
        next_action = auth_flow.get('actions', {}).get('next', {})
        
        if next_action.get('type') == 'provider_selection':
            # Show provider selection page
            providers = next_action.get('providers', [])
            return render_template('provider_selection.html', 
                                payment_id=payment_id,
                                providers=providers)
        
        elif next_action.get('type') == 'redirect' and next_action.get('uri'):
            # Redirect to bank page
            return redirect(next_action['uri'])
            
        return render_template('payment_list.html', 
                            payments=[], 
                            error=f"Unexpected next action: {next_action.get('type')}")
                            
    except Exception as e:
        print(f"\nAuthorization error: {str(e)}")
        return render_template('payment_list.html', 
                            payments=[], 
                            error=f"Authorization error: {str(e)}")


@app.route('/payments/provider-selection/<payment_id>', methods=['POST'])
def submit_provider_selection(payment_id):
    """Handle provider selection submission"""
    try:
        provider_id = request.form.get('provider_id')
        scheme_id = request.form.get('scheme_id')
        
        if not provider_id or not scheme_id:
            return render_template('payment_list.html', 
                               payments=[], 
                               error="Missing provider or scheme ID")
        
        # Get HPP link
        result, status_code = payment_lister.submit_provider_selection(
            payment_id, 
            provider_id, 
            scheme_id
        )
        
        if status_code >= 400:
            error_message = result.get('error', 'Unknown error')
            if 'details' in result:
                error_message += f"\nDetails: {result['details']}"
            return render_template('payment_list.html', 
                               payments=[], 
                               error=error_message)
        
        # Redirect to HPP
        if 'redirect_url' in result:
            print(f"\nRedirecting to HPP: {result['redirect_url']}")
            return redirect(result['redirect_url'])
            
        # If no redirect URL, show error
        return render_template('payment_list.html', 
                           payments=[], 
                           error="No redirect URL found in response")
            
    except Exception as e:
        print(f"\nProvider selection error: {str(e)}")
        return render_template('payment_list.html', 
                           payments=[], 
                           error=f"Provider selection error: {str(e)}")


@app.route('/payments/<payment_id>')
def payment_details(payment_id):
    """Display details of a specific payment"""
    try:
        result, status_code = payment_lister.get_payment_details(payment_id)  # Using renamed instance
        if status_code >= 400:
            return render_template('payment_details.html', error=result)
        return render_template('payment_details.html', payment=result)
    except Exception as e:
        return render_template('payment_details.html', error=str(e))


if __name__ == "__main__":
    app.run(debug=True, host='127.0.0.1', port=5001, threaded=True)
