"""Metrics calculation and normalization utilities"""
import re


def normalize(field_name: str, value: str) -> str:
    """Normalize value based on field type for comparison"""
    if not value:
        return ""
    
    value = value.strip().lower()
    
    if field_name == "invoice_number":
        # Remove prefixes and keep alphanumeric only
        value = re.sub(r'^(invoice|inv|#)\s*[:#-]?\s*', '', value, flags=re.IGNORECASE)
        value = re.sub(r'[^a-z0-9]', '', value)
        return value
    
    elif field_name == "date":
        # Keep digits and separators, basic normalization
        value = value.replace(" ", "")
        # Try to detect and normalize common formats to YYYY-MM-DD
        # Pattern: DD/MM/YYYY or MM/DD/YYYY with 4-digit year
        if re.match(r'\d{2}[/-]\d{2}[/-]\d{4}', value):
            parts = re.split(r'[/-]', value)
            if len(parts) == 3:
                # If third part is year (4 digits), reorder to YYYY-MM-DD
                if len(parts[2]) == 4:
                    # Assume MM/DD/YYYY or DD/MM/YYYY - we'll just use as-is for matching
                    return value.replace('/', '-')
        return value.replace('/', '-')
    
    elif field_name == "total_amount":
        # Remove currency symbols, commas, spaces
        value = re.sub(r'[$€£¥,\s]', '', value)
        return value
    
    elif field_name == "vendor_name":
        # Lower, strip, collapse spaces, remove trailing punctuation
        value = re.sub(r'\s+', ' ', value)
        value = re.sub(r'[.,;:!?]+$', '', value)
        return value.strip()
    
    else:
        # Default: collapse spaces
        return re.sub(r'\s+', ' ', value).strip()


def compute_metrics(corrections, predictions_v0, predictions_v1):
    """
    Compute evaluation metrics comparing v0 and v1 predictions against corrections.
    
    Args:
        corrections: list of (document_id, field_name, corrected_value, time_spent_ms)
        predictions_v0: dict[(doc_id, field)] -> (value, confidence)
        predictions_v1: dict[(doc_id, field)] -> (value, confidence)
    
    Returns:
        dict with metrics
    """
    if not corrections:
        return {
            "num_documents": 0,
            "num_corrections": 0,
            "pairs_evaluated": 0,
            "avg_time_per_correction_ms": 0.0,
            "auto_accept_rate_after_v1": 0.0,
            "f1_v0": 0.0,
            "f1_v1": 0.0,
            "delta_f1": 0.0
        }
    
    # Get unique documents
    doc_ids = set(c[0] for c in corrections)
    num_documents = len(doc_ids)
    num_corrections = len(corrections)
    
    # Calculate average time per correction
    total_time = sum(c[3] for c in corrections)
    avg_time_per_correction_ms = total_time / num_corrections if num_corrections > 0 else 0.0
    
    # Evaluate pairs
    pairs_evaluated = len(corrections)
    correct_v0 = 0
    correct_v1 = 0
    auto_accept_count = 0
    
    for doc_id, field_name, corrected_value, _ in corrections:
        key = (doc_id, field_name)
        
        # Normalize ground truth
        normalized_truth = normalize(field_name, corrected_value)
        
        # Get v0 prediction
        v0_value, v0_conf = predictions_v0.get(key, ("", 0.0))
        normalized_v0 = normalize(field_name, v0_value)
        if normalized_v0 == normalized_truth:
            correct_v0 += 1
        
        # Get v1 prediction
        v1_value, v1_conf = predictions_v1.get(key, ("", 0.0))
        normalized_v1 = normalize(field_name, v1_value)
        if normalized_v1 == normalized_truth:
            correct_v1 += 1
        
        # Check if v1 would be auto-accepted (confidence >= 0.90)
        if v1_conf >= 0.90:
            auto_accept_count += 1
    
    # Compute F1 scores (accuracy in this case)
    f1_v0 = correct_v0 / pairs_evaluated if pairs_evaluated > 0 else 0.0
    f1_v1 = correct_v1 / pairs_evaluated if pairs_evaluated > 0 else 0.0
    delta_f1 = f1_v1 - f1_v0
    
    auto_accept_rate = auto_accept_count / pairs_evaluated if pairs_evaluated > 0 else 0.0
    
    return {
        "num_documents": num_documents,
        "num_corrections": num_corrections,
        "pairs_evaluated": pairs_evaluated,
        "avg_time_per_correction_ms": round(avg_time_per_correction_ms, 2),
        "auto_accept_rate_after_v1": round(auto_accept_rate, 4),
        "f1_v0": round(f1_v0, 4),
        "f1_v1": round(f1_v1, 4),
        "delta_f1": round(delta_f1, 4)
    }

