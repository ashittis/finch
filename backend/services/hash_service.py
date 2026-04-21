import hashlib
import json


def sha256(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def compute_audit_hash(
    portfolio_id: int,
    action: str,
    ticker: str,
    quantity: int,
    avg_buy_price: float,
    previous_hash: str,
) -> str:
    raw = f"{portfolio_id}{action}{ticker}{quantity}{avg_buy_price}{previous_hash}"
    return sha256(raw)


def compute_chat_hash(
    session_id: int,
    role: str,
    content: str,
    previous_hash: str,
) -> str:
    raw = f"{session_id}{role}{content}{previous_hash}"
    return sha256(raw)


def compute_content_hash(content: str) -> str:
    return sha256(content)


def compute_recommendation_input_hash(input_data: dict) -> str:
    return sha256(json.dumps(input_data, sort_keys=True, default=str))


def compute_recommendation_output_hash(output_data: dict) -> str:
    return sha256(json.dumps(output_data, sort_keys=True, default=str))


def verify_chain(records: list, hash_field: str, prev_hash_field: str, compute_fn) -> bool:
    """Generic chain verification. Returns True if chain is valid."""
    for i, record in enumerate(records):
        expected = compute_fn(record)
        actual = getattr(record, hash_field)
        if expected != actual:
            return False
        if i > 0:
            prev_actual = getattr(record, prev_hash_field)
            prev_expected = getattr(records[i - 1], hash_field)
            if prev_actual != prev_expected:
                return False
    return True
