from django import forms
from django.core.files.uploadedfile import UploadedFile

from .models import (
    Facing,
    LAND_PROPERTY_TYPES,
    Enquiry,
    Property,
    PropertyImage,
    PropertyType,
)
from .validators import (
    normalize_phone,
    validate_property_image_content,
    validate_property_image_size,
    validate_submission_image_extension,
)
from .widgets import AdminPropertyImageWidget, MultiFileInput

MAX_SUBMISSION_IMAGES = 12


class PropertyForm(forms.ModelForm):
    class Meta:
        model = Property
        fields = '__all__'

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('property_type') in LAND_PROPERTY_TYPES:
            cleaned['bedrooms'] = None
            cleaned['bathrooms'] = None
        return cleaned


class PropertyImageForm(forms.ModelForm):
    class Meta:
        model = PropertyImage
        fields = ('image', 'alt_text', 'is_primary', 'sort_order')
        widgets = {
            'image': AdminPropertyImageWidget(attrs={'class': 'property-image-input'}),
            'is_primary': forms.CheckboxInput(attrs={'class': 'property-primary-checkbox'}),
            'sort_order': forms.NumberInput(attrs={'class': 'property-sort-order'}),
        }

    def clean(self):
        cleaned = super().clean()
        # The DB-level partial constraint enforces a single primary image and
        # the model's save() reconciles cross-row changes in one transaction.
        # Django's per-form constraint check only sees the pre-save DB state,
        # so it wrongly rejects legitimate primary switches.
        self._validate_constraints = False
        return cleaned

    def clean_sort_order(self):
        value = self.cleaned_data.get('sort_order')
        return 0 if value is None else value

    def has_changed(self):
        # New rows the admin left without an image file are ignored so the
        # inline formset skips them entirely. Existing rows keep normal
        # behaviour (editing alt text, ordering or clearing the file).
        changed = super().has_changed()
        image_html_name = self.add_prefix('image')
        if changed and not self.instance.pk and not self.files.get(image_html_name):
            return False
        return changed


class EnquiryForm(forms.ModelForm):
    """Base enquiry form. Phone is normalized to a plain 10-digit number."""

    class Meta:
        model = Enquiry
        fields = '__all__'

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        normalized = normalize_phone(phone)
        if normalized is None:
            raise forms.ValidationError(
                'Enter a valid 10-digit Indian mobile number.'
            )
        return normalized


class ContactEnquiryForm(EnquiryForm):
    """Public contact page form."""

    class Meta(EnquiryForm.Meta):
        fields = ('name', 'phone', 'email', 'enquiry_type', 'message')
        labels = {
            'enquiry_type': 'Enquiry Type',
        }
        widgets = {
            'name': forms.TextInput(attrs={
                'placeholder': 'Your full name',
                'autocomplete': 'name',
            }),
            'phone': forms.TextInput(attrs={
                'placeholder': '10-digit mobile number',
                'autocomplete': 'tel',
                'inputmode': 'tel',
            }),
            'email': forms.EmailInput(attrs={
                'placeholder': 'Optional - we reply here',
                'autocomplete': 'email',
            }),
            'enquiry_type': forms.Select(),
            'message': forms.Textarea(attrs={
                'placeholder': 'Tell us what you are looking for...',
                'rows': 5,
            }),
        }


class PropertyEnquiryForm(EnquiryForm):
    """Property details page form. Property and type are set on save."""

    class Meta(EnquiryForm.Meta):
        fields = ('name', 'phone', 'email', 'message')
        widgets = {
            'name': forms.TextInput(attrs={
                'placeholder': 'Your full name',
                'autocomplete': 'name',
            }),
            'phone': forms.TextInput(attrs={
                'placeholder': '10-digit mobile number',
                'autocomplete': 'tel',
                'inputmode': 'tel',
            }),
            'email': forms.EmailInput(attrs={
                'placeholder': 'Optional - we reply here',
                'autocomplete': 'email',
            }),
            'message': forms.Textarea(attrs={
                'placeholder': 'Do you want to schedule a visit or need '
                                'more details?',
                'rows': 4,
            }),
        }


class SellPropertyForm(forms.Form):
    """Public "Sell Your Property" form.

    Owner contact details live on the submission; property details become an
    unpublished ``Property`` (plus ``PropertyImage`` rows) once saved.
    """

    owner_name = forms.CharField(
        max_length=150,
        label='Owner Name',
        widget=forms.TextInput(attrs={
            'placeholder': 'Your full name',
            'autocomplete': 'name',
        }),
    )
    owner_mobile = forms.CharField(
        max_length=16,
        label='Mobile Number',
        widget=forms.TextInput(attrs={
            'placeholder': '10-digit mobile number',
            'autocomplete': 'tel',
            'inputmode': 'tel',
        }),
    )
    owner_whatsapp = forms.CharField(
        max_length=16,
        required=False,
        label='WhatsApp Number',
        widget=forms.TextInput(attrs={
            'placeholder': 'Optional - same as mobile if blank',
            'autocomplete': 'tel',
            'inputmode': 'tel',
        }),
    )
    title = forms.CharField(
        max_length=200,
        label='Property Title',
        widget=forms.TextInput(attrs={
            'placeholder': 'e.g. 2BHK house in Sirkali town',
        }),
    )
    property_type = forms.ChoiceField(
        choices=[('', 'Select a property type')] + PropertyType.choices,
        label='Property Type',
    )
    location = forms.CharField(
        max_length=255,
        required=False,
        label='Location',
        widget=forms.TextInput(attrs={
            'placeholder': 'Area, town or locality',
        }),
    )
    address = forms.CharField(
        required=False,
        label='Address',
        widget=forms.Textarea(attrs={
            'placeholder': 'Full address of the property (optional)',
            'rows': 3,
        }),
    )
    price = forms.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        label='Price (₹)',
        widget=forms.NumberInput(attrs={
            'placeholder': 'Expected price in rupees',
        }),
    )
    land_area = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        label='Land Area',
        widget=forms.NumberInput(attrs={
            'placeholder': 'In cents / acres / sqft',
        }),
    )
    built_up_area = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        label='Built-up Area (sqft)',
        widget=forms.NumberInput(attrs={'placeholder': 'In square feet'}),
    )
    bedrooms = forms.IntegerField(
        min_value=0,
        required=False,
        label='Bedrooms',
        widget=forms.NumberInput(attrs={'min': 0}),
    )
    bathrooms = forms.IntegerField(
        min_value=0,
        required=False,
        label='Bathrooms',
        widget=forms.NumberInput(attrs={'min': 0}),
    )
    facing = forms.ChoiceField(
        choices=[('', 'Select facing (optional)')] + Facing.choices,
        required=False,
        label='Facing',
    )
    description = forms.CharField(
        required=False,
        label='Description',
        widget=forms.Textarea(attrs={
            'placeholder': 'Tell buyers about the property...',
            'rows': 5,
        }),
    )
    images = forms.Field(
        required=False,
        label='Property Images',
        widget=MultiFileInput(attrs={
            'accept': 'image/jpeg,image/png',
        }),
    )

    def clean_owner_mobile(self):
        value = (self.cleaned_data.get('owner_mobile') or '').strip()
        normalized = normalize_phone(value)
        if normalized is None:
            raise forms.ValidationError(
                'Enter a valid 10-digit Indian mobile number '
                '(e.g. 9876543210 or +91 98765 43210).'
            )
        return normalized

    def clean_owner_whatsapp(self):
        value = (self.cleaned_data.get('owner_whatsapp') or '').strip()
        if not value:
            return ''
        normalized = normalize_phone(value)
        if normalized is None:
            raise forms.ValidationError(
                'Enter a valid 10-digit Indian mobile number '
                '(e.g. 9876543210 or +91 98765 43210).'
            )
        return normalized

    def clean_images(self):
        try:
            files = self.files.getlist('images')
        except AttributeError:
            files = self.files.get('images') or []
            if isinstance(files, UploadedFile):
                files = [files]
        if len(files) > MAX_SUBMISSION_IMAGES:
            raise forms.ValidationError(
                f'You can upload a maximum of {MAX_SUBMISSION_IMAGES} images.'
            )
        for file in files:
            validate_submission_image_extension(file)
            validate_property_image_size(file)
            validate_property_image_content(file)
        return files

    def clean(self):
        cleaned = super().clean()
        # Land/plot types never have bedrooms or bathrooms.
        if cleaned.get('property_type') in LAND_PROPERTY_TYPES:
            cleaned['bedrooms'] = None
            cleaned['bathrooms'] = None
        return cleaned
