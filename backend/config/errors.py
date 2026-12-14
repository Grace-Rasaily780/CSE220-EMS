from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError
from rest_framework.views import exception_handler


def handler(exc, context):
    """Turn Django validation errors (password rules, model checks) into 400 responses."""
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError({"detail": exc.messages})
    return exception_handler(exc, context)
