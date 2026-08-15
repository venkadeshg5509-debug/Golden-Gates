"""Django storage backend backed by a Supabase Storage bucket.

Files are uploaded, downloaded and deleted through the Supabase Storage REST
API using the service-role key. Credentials stay server-side in environment
variables and are never exposed to the frontend.
"""

import mimetypes
from urllib.parse import quote

import httpx
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import File
from django.core.files.storage import Storage


class SupabaseStorage(Storage):
    """Store files in a Supabase Storage bucket via its REST API."""

    def __init__(
        self,
        bucket=None,
        base_url=None,
        service_role_key=None,
        public=None,
        **kwargs,
    ):
        self.bucket = bucket or getattr(
            settings, 'SUPABASE_STORAGE_BUCKET', 'property-images'
        )
        self.base_url = (
            base_url or getattr(settings, 'SUPABASE_URL', '')
        ).rstrip('/')
        self.service_role_key = (
            service_role_key
            or getattr(settings, 'SUPABASE_SERVICE_ROLE_KEY', '')
        )
        self.public = (
            getattr(settings, 'SUPABASE_STORAGE_PUBLIC', True)
            if public is None
            else public
        )
        super().__init__()

    def _require_config(self):
        if not self.bucket:
            raise ImproperlyConfigured(
                'Supabase storage bucket is not configured '
                '(SUPABASE_STORAGE_BUCKET).'
            )
        if not self.base_url:
            raise ImproperlyConfigured('SUPABASE_URL is not set.')
        if not self.service_role_key:
            raise ImproperlyConfigured(
                'SUPABASE_SERVICE_ROLE_KEY is not set. Storage uploads '
                'require the service-role key.'
            )

    def _api(self, method, path, **kwargs):
        """Perform a Supabase Storage REST API request."""
        self._require_config()
        headers = kwargs.pop('headers', {})
        headers.setdefault('apikey', self.service_role_key)
        headers.setdefault('Authorization', f'Bearer {self.service_role_key}')

        url = f'{self.base_url}/storage/v1/{path}'
        try:
            response = httpx.request(method, url, headers=headers, timeout=60, **kwargs)
        except httpx.HTTPError as exc:
            raise IOError(f'Supabase Storage request failed: {exc}') from exc

        if response.status_code >= 400:
            raise IOError(
                f'Supabase Storage error ({response.status_code}): '
                f'{response.text}'
            )
        return response

    def _save(self, name, content):
        self._require_config()
        name = name.replace('\\', '/')
        content.seek(0)
        data = content.read()
        content_type = (
            getattr(content, 'content_type', None)
            or mimetypes.guess_type(name)[0]
            or 'application/octet-stream'
        )
        self._api(
            'POST',
            f'object/{self.bucket}/{quote(name)}',
            content=data,
            headers={'Content-Type': content_type, 'x-upsert': 'true'},
        )
        return name

    def _open(self, name, mode='rb'):
        response = self._api('GET', f'object/{self.bucket}/{quote(name)}')
        from django.core.files.base import ContentFile

        return File(ContentFile(response.content), name)

    def url(self, name):
        if not self.base_url:
            raise ImproperlyConfigured('SUPABASE_URL is not set.')
        if not self.bucket:
            raise ImproperlyConfigured(
                'Supabase storage bucket is not configured.'
            )
        if self.public:
            return (
                f'{self.base_url}/storage/v1/object/public/'
                f'{self.bucket}/{quote(name)}'
            )
        response = self._api(
            'POST',
            f'object/sign/{self.bucket}/{quote(name)}',
            json={'expiresIn': 3600},
        )
        return f"{self.base_url}{response.json().get('signedURL', '')}"

    def _info(self, name):
        directory, sep, filename = name.rpartition('/')
        if sep:
            prefix = f'{directory}/'
            target = filename
        else:
            prefix = ''
            target = name
        response = self._api(
            'POST',
            f'object/list/{self.bucket}',
            json={
                'prefix': prefix,
                'limit': 1000,
                'sortBy': {'column': 'name', 'order': 'asc'},
            },
        )
        for item in response.json() or []:
            if item.get('name') == target:
                return item
        return None

    def exists(self, name):
        try:
            return self._info(name) is not None
        except IOError:
            return False

    def size(self, name):
        item = self._info(name)
        if item is None:
            raise FileNotFoundError(name)
        return int(item.get('metadata', {}).get('size', 0))

    def delete(self, name):
        if not name:
            return
        self._api(
            'DELETE',
            f'object/{self.bucket}',
            json={'prefixes': [name]},
        )

    def get_available_name(self, name, max_length=None):
        # Upload paths include a UUID, so collisions are practically
        # impossible and the default exists() round-trip can be skipped.
        return name

    def create_bucket(self, public=None, file_size_limit=None, allowed_mime_types=None):
        """Create the bucket if it does not already exist."""
        body = {
            'id': self.bucket,
            'name': self.bucket,
            'public': self.public if public is None else public,
        }
        if file_size_limit is not None:
            body['file_size_limit'] = file_size_limit
        if allowed_mime_types is not None:
            body['allowed_mime_types'] = allowed_mime_types
        try:
            self._api('POST', 'bucket', json=body)
            return True
        except IOError as exc:
            if 'already' in str(exc).lower() or 'duplicate' in str(exc).lower():
                return False
            raise


supabase_storage = SupabaseStorage()
