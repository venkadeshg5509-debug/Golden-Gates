from django import forms


class MultiFileInput(forms.FileInput):
    """File input that accepts multiple files on a single upload field."""

    allow_multiple_selected = True


class AdminPropertyImageWidget(forms.ClearableFileInput):
    """File input with a thumbnail preview for property images.

    Uploads still go through the normal form pipeline and are stored in
    Supabase Storage by the project-wide default storage backend.
    """

    template_name = 'admin/properties/widgets/property_image_input.html'

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        image_url = ''
        if value:
            try:
                image_url = value.url
            except Exception:
                image_url = ''
        attrs = context['widget']['attrs']
        existing_class = attrs.get('class', '')
        attrs['class'] = (existing_class + ' property-image-file').strip()
        attrs['accept'] = 'image/*'
        context['widget']['image_url'] = image_url
        return context
