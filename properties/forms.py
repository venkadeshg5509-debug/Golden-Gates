from django import forms

from .models import LAND_PROPERTY_TYPES, Enquiry, Property, PropertyImage
from .validators import normalize_phone
from .widgets import AdminPropertyImageWidget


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
