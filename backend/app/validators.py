"""Input validation for name analysis."""
from .config import MAX_NAME_LENGTH, ALLOWED_CHARS


class ValidationError(Exception):
    """Raised when input validation fails."""
    def __init__(self, message: str, code: str):
        self.message = message
        self.code = code


def validate_name(name: str) -> None:
    """Validate a single name. Raises ValidationError if invalid."""
    if not name or not name.strip():
        raise ValidationError("Имя не может быть пустым", "EMPTY_NAME")
    
    stripped = name.strip()
    if len(stripped) > MAX_NAME_LENGTH:
        raise ValidationError(
            f"Имя слишком длинное (максимум {MAX_NAME_LENGTH} символов)",
            "NAME_TOO_LONG"
        )
    
    invalid_chars = [c for c in stripped if c not in ALLOWED_CHARS]
    if invalid_chars:
        raise ValidationError(
            f"Недопустимые символы в имени: {''.join(set(invalid_chars)[:5])}",
            "INVALID_CHARS"
        )
