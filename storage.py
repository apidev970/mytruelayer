import json
import os

class Storage:
    def __init__(self, filename='payment_data.json'):
        self.filename = filename
        self.data = self.load()

    def load(self):
        """Load data from file"""
        try:
            if os.path.exists(self.filename):
                with open(self.filename, 'r') as f:
                    return json.load(f)
            return {
                'payment_ids': [],
                'resource_tokens': {}
            }
        except Exception as e:
            print(f"Error loading storage: {e}")
            return {
                'payment_ids': [],
                'resource_tokens': {}
            }

    def save(self):
        """Save data to file"""
        try:
            with open(self.filename, 'w') as f:
                json.dump(self.data, f, indent=2)
        except Exception as e:
            print(f"Error saving storage: {e}")

    def add_payment(self, payment_id, resource_token=None):
        """Add a payment ID and optionally its resource token"""
        if payment_id not in self.data['payment_ids']:
            self.data['payment_ids'].insert(0, payment_id)  # Add to start of list
        if resource_token:
            self.data['resource_tokens'][payment_id] = resource_token
        self.save()

    def get_payment_ids(self):
        """Get list of payment IDs"""
        return self.data['payment_ids']

    def get_resource_token(self, payment_id):
        """Get resource token for a payment ID"""
        return self.data['resource_tokens'].get(payment_id)

    def clear(self):
        """Clear all stored data"""
        self.data = {
            'payment_ids': [],
            'resource_tokens': {}
        }
        self.save()
