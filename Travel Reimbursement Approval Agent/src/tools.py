import json

import json
import os

def get_policy_limits() -> str:
    """
    Reads policy limits from data/limits.json and returns them as a string.
    """
    # Build path to your existing file
    file_path = os.path.join(os.getcwd(), "data", "limits.json")
    
    try:
        with open(file_path, "r") as f:
            data = json.load(f)
            return json.dumps(data)
    except FileNotFoundError:
        return json.dumps({"error": "Policy limits file not found"})
    except json.JSONDecodeError:
        return json.dumps({"error": "Policy limits file is corrupted"})
    
def check_receipt_requirements(amount: float, receipt_attached: bool) -> str:
    """
    Evaluates if an expense meets the receipt requirements based on its amount.
    """
    if amount > 25.0 and not receipt_attached:
        return "VIOLATION: Expense exceeds $25 and is missing a required receipt. Item cannot be fully approved."
    return "PASS: Receipt requirements met."