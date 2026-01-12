"""Simple v1 extraction logic using regex patterns"""
import re
from typing import Optional


def extract_invoice_number(content: str) -> tuple[str, float]:
    """Extract invoice number from content"""
    # Try pattern 1: INV-123 or INV 123 or INV123
    match = re.search(r"\bINV[- ]?\d+\b", content, re.IGNORECASE)
    if match:
        return match.group(0), 0.95
    
    # Try pattern 2: Invoice #123 or Invoice No: 123
    match = re.search(r"(?:Invoice\s*#|Invoice\s*No\.?|Invoice\s*Number)\s*[:#]?\s*([A-Za-z0-9-]+)", content, re.IGNORECASE)
    if match:
        return match.group(1), 0.95
    
    return "", 0.10


def extract_date(content: str) -> tuple[str, float]:
    """Extract date from content"""
    # Try pattern 1: YYYY-MM-DD
    match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", content)
    if match:
        return match.group(0), 0.95
    
    # Try pattern 2: MM/DD/YYYY or DD/MM/YYYY
    match = re.search(r"\b\d{2}/\d{2}/\d{4}\b", content)
    if match:
        return match.group(0), 0.95
    
    return "", 0.10


def extract_total_amount(content: str) -> tuple[str, float]:
    """Extract total amount from content"""
    # Try pattern 1: $1,250.00
    match = re.search(r"\$\s?\d{1,3}(?:,\d{3})*(?:\.\d{2})?", content)
    if match:
        return match.group(0).replace(" ", ""), 0.95
    
    # Try pattern 2: 1,250.00 or 1250.00
    match = re.search(r"\b\d{1,3}(?:,\d{3})*(?:\.\d{2})\b", content)
    if match:
        return match.group(0), 0.95
    
    return "", 0.10


def extract_vendor_name(content: str, corrected_vendors: set[str]) -> tuple[str, float]:
    """Extract vendor name from content, using corrections as hints"""
    # First check if any corrected vendor name appears in content
    content_lower = content.lower()
    for vendor in corrected_vendors:
        if vendor.lower() in content_lower:
            return vendor, 0.95
    
    # Try pattern: "from Company Name"
    match = re.search(r"\bfrom\s+([A-Za-z0-9&.,' -]{2,})", content, re.IGNORECASE)
    if match:
        vendor = match.group(1).strip()
        # Take until end of word/sentence
        vendor = re.split(r'[.\n]', vendor)[0].strip()[:60]
        if vendor:
            return vendor, 0.85
    
    # Fallback: use first non-empty line (max 60 chars)
    lines = [line.strip() for line in content.split('\n') if line.strip()]
    if lines:
        return lines[0][:60], 0.75
    
    return "", 0.10


def extract_all_fields(content: str, corrected_vendors: set[str]) -> dict:
    """Extract all fields from document content"""
    inv_num, inv_conf = extract_invoice_number(content)
    date, date_conf = extract_date(content)
    amount, amount_conf = extract_total_amount(content)
    vendor, vendor_conf = extract_vendor_name(content, corrected_vendors)
    
    return {
        "invoice_number": {"value": inv_num, "confidence": inv_conf},
        "date": {"value": date, "confidence": date_conf},
        "total_amount": {"value": amount, "confidence": amount_conf},
        "vendor_name": {"value": vendor, "confidence": vendor_conf},
    }

