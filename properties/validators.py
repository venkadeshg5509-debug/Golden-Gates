"""Validators for property image uploads.

Each validator keeps production uploads restricted to safe image files.
"""

import re
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from PIL import Image

ALLOWED_EXTENSIONS = ['jpg', 'jpeg', 'png', 'gif', 'webp', 'avif']

validate_property_image_extension = FileExtensionValidator(
    allowed_extensions=ALLOWED_EXTENSIONS
)

# Public "Sell Your Property" submissions accept only JPG/JPEG/PNG.
SUBMISSION_ALLOWED_EXTENSIONS = ['jpg', 'jpeg', 'png']

validate_submission_image_extension = FileExtensionValidator(
    allowed_extensions=SUBMISSION_ALLOWED_EXTENSIONS
)


def normalize_phone(value):
    """Normalize a phone number to a plain 10-digit Indian mobile number.

    Accepts optional +91 country code, leading 0, spaces, dashes, dots and
    brackets. Returns the normalized number or None when invalid.
    """
    digits = re.sub(r'[\s\-().+]', '', str(value or ''))
    if digits.startswith('91') and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith('0') and len(digits) == 11:
        digits = digits[1:]
    if re.fullmatch(r'[6-9]\d{9}', digits):
        return digits
    return None


def validate_phone(value):
    """Django model/form validator for enquiry phone numbers."""
    if normalize_phone(value) is None:
        raise ValidationError(
            'Enter a valid 10-digit Indian mobile number '
            '(e.g. 9876543210 or +91 98765 43210).'
        )


def validate_property_image_size(file):
    """Reject files that exceed the configured maximum size."""
    max_size = settings.SUPABASE_MAX_IMAGE_SIZE
    if file.size and file.size > max_size:
        raise ValidationError(
            f'Image is too large. Maximum size is '
            f'{max_size // (1024 * 1024)} MB.'
        )


def validate_property_image_content(file):
    """Reject anything that is not a decodable image of an allowed format."""
    image_format = None
    try:
        position = file.tell()
        file.seek(0)
        data = file.read()
        with Image.open(BytesIO(data)) as image:
            image_format = (image.format or '').lower()
            image.verify()
    except Exception:
        raise ValidationError('The uploaded file is not a valid image.')
    finally:
        try:
            file.seek(position)
        except ValueError:
            pass

    if image_format not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            'Unsupported image format. Allowed formats: '
            + ', '.join(ALLOWED_EXTENSIONS)
        )
