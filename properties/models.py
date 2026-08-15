import os
import uuid

from django.db import models

from .validators import (
    validate_phone,
    validate_property_image_content,
    validate_property_image_extension,
    validate_property_image_size,
)

def property_image_upload_to(instance, filename):
    """Build a unique storage path under the property folder.

    The UUID prefix keeps names collision-free even when two files share the
    same original filename.
    """
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.avif'):
        extension = '.jpg'
    folder = (
        f'properties/{instance.property_id}'
        if instance.property_id
        else 'properties/tmp'
    )
    return f'{folder}/{uuid.uuid4().hex}{extension}'


class PropertyType(models.TextChoices):
    LAND_PLOT = 'land_plot', 'Land / Plot'
    RESIDENTIAL_HOUSE = 'residential_house', 'Residential House'
    APARTMENT_FLAT = 'apartment_flat', 'Apartment / Flat'
    VILLA = 'villa', 'Villa'
    COMMERCIAL_PROPERTY = 'commercial_property', 'Commercial Property'
    AGRICULTURAL_LAND = 'agricultural_land', 'Agricultural Land'
    FARM_LAND = 'farm_land', 'Farm Land'
    COMMERCIAL_LAND = 'commercial_land', 'Commercial Land'
    OTHER = 'other', 'Other'


class ListingType(models.TextChoices):
    FOR_SALE = 'sale', 'For Sale'
    FOR_RENT = 'rent', 'For Rent'


class PropertyStatus(models.TextChoices):
    AVAILABLE = 'available', 'Available'
    SOLD = 'sold', 'Sold'
    RENTED = 'rented', 'Rented'
    PENDING = 'pending', 'Pending'


class Facing(models.TextChoices):
    NORTH = 'north', 'North'
    SOUTH = 'south', 'South'
    EAST = 'east', 'East'
    WEST = 'west', 'West'
    NORTHEAST = 'north_east', 'North-East'
    NORTHWEST = 'north_west', 'North-West'
    SOUTHEAST = 'south_east', 'South-East'
    SOUTHWEST = 'south_west', 'South-West'


LAND_PROPERTY_TYPES = frozenset({
    PropertyType.LAND_PLOT,
    PropertyType.AGRICULTURAL_LAND,
    PropertyType.FARM_LAND,
    PropertyType.COMMERCIAL_LAND,
})


class Property(models.Model):
    # Basic Information
    title = models.CharField(max_length=200)
    property_type = models.CharField(
        max_length=32,
        choices=PropertyType.choices,
        default=PropertyType.RESIDENTIAL_HOUSE,
    )
    listing_type = models.CharField(
        max_length=16,
        choices=ListingType.choices,
        default=ListingType.FOR_SALE,
    )
    status = models.CharField(
        max_length=16,
        choices=PropertyStatus.choices,
        default=PropertyStatus.AVAILABLE,
    )
    featured = models.BooleanField(
        default=False,
        help_text='Feature this property on the website homepage.',
    )
    is_published = models.BooleanField(
        default=False,
        help_text='Show this property on the website.',
    )

    # Location
    location = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)

    # Property Details
    price = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    land_area = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text='Land area for plots/farms, or land of a house. '
                  'Leave blank if not applicable.',
    )
    built_up_area = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    bedrooms = models.PositiveIntegerField(
        null=True, blank=True,
        help_text='Not required for land/plot properties.',
    )
    bathrooms = models.PositiveIntegerField(
        null=True, blank=True,
        help_text='Not required for land/plot properties.',
    )
    facing = models.CharField(
        max_length=32, choices=Facing.choices, blank=True
    )
    amenities = models.TextField(
        blank=True,
        help_text='Comma separated, e.g. Car parking, Security, Garden.',
    )
    description = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def is_land(self):
        return self.property_type in LAND_PROPERTY_TYPES

    @property
    def primary_image(self):
        return self.images.filter(is_primary=True).first()


class PropertyImage(models.Model):
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(
        upload_to=property_image_upload_to,
        blank=True,
        validators=[
            validate_property_image_extension,
            validate_property_image_size,
            validate_property_image_content,
        ],
    )
    alt_text = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = 'Image'
        verbose_name_plural = 'Images'
        constraints = [
            models.UniqueConstraint(
                fields=['property'],
                condition=models.Q(is_primary=True),
                name='unique_primary_image_per_property',
            ),
        ]

    def __str__(self):
        return self.alt_text or f'{self.property} - {self.image.name}'

    def save(self, *args, **kwargs):
        if self.is_primary:
            PropertyImage.objects.filter(
                property=self.property,
                is_primary=True,
            ).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)


class EnquiryType(models.TextChoices):
    PROPERTY = 'property', 'Property Enquiry'
    GENERAL = 'general', 'General Enquiry'
    SELL = 'sell', 'Sell Property'
    BUY = 'buy', 'Buy Property'
    RENT = 'rent', 'Rent Property'


class EnquiryStatus(models.TextChoices):
    NEW = 'new', 'New'
    CONTACTED = 'contacted', 'Contacted'
    FOLLOW_UP = 'follow_up', 'Follow-up'
    COMPLETED = 'completed', 'Completed'
    CANCELLED = 'cancelled', 'Cancelled'


class Enquiry(models.Model):
    property = models.ForeignKey(
        Property,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='enquiries',
        help_text='Property this enquiry refers to (optional).',
    )
    name = models.CharField(max_length=150)
    phone = models.CharField(
        max_length=16,
        validators=[validate_phone],
        help_text='10-digit Indian mobile number.',
    )
    email = models.EmailField(blank=True)
    message = models.TextField()
    enquiry_type = models.CharField(
        max_length=20,
        choices=EnquiryType.choices,
        default=EnquiryType.GENERAL,
    )
    status = models.CharField(
        max_length=20,
        choices=EnquiryStatus.choices,
        default=EnquiryStatus.NEW,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Enquiry'
        verbose_name_plural = 'Enquiries'

    def __str__(self):
        return f'{self.name} - {self.get_enquiry_type_display()}'


class SubmissionStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'


class PropertySubmission(models.Model):
    """A public "Sell Your Property" submission.

    The submitted property details are stored as a real, unpublished
    ``Property`` (with ``PropertyImage`` rows uploaded to Supabase Storage).
    Only an admin approval flips the property to published, so pending
    submissions never appear on the public site. Owner contact details live
    here; everything property-related is reused from ``Property``.
    """

    property = models.OneToOneField(
        Property,
        on_delete=models.CASCADE,
        related_name='submission',
        null=True,
        blank=True,
        help_text='The unpublished Property record created from this submission.',
    )
    status = models.CharField(
        max_length=16,
        choices=SubmissionStatus.choices,
        default=SubmissionStatus.PENDING,
        help_text='New submissions start as Pending and only appear on the '
                  'website once approved.',
    )
    owner_name = models.CharField(max_length=150)
    owner_mobile = models.CharField(
        max_length=16,
        validators=[validate_phone],
        help_text='10-digit Indian mobile number.',
    )
    owner_whatsapp = models.CharField(
        max_length=16,
        blank=True,
        validators=[validate_phone],
        help_text='Optional WhatsApp number. Leave blank to use the mobile number.',
    )
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Property submission'
        verbose_name_plural = 'Property submissions'

    def __str__(self):
        title = self.property.title if self.property else 'New submission'
        return f'{self.owner_name} - {title}'
