import logging
import os
from flask import current_app

logger = logging.getLogger(__name__)


def upload_file(data: bytes, filename: str, content_type: str = 'application/octet-stream') -> str | None:
    """
    Upload file to Azure Blob Storage. Falls back to local storage if Azure is unavailable.
    Returns the file URL or local path.
    """
    try:
        return _upload_to_azure(data, filename, content_type)
    except Exception as e:
        logger.warning(f"Azure Blob Storage upload failed, using local fallback: {e}")
        return _save_locally(data, filename)


def _upload_to_azure(data: bytes, filename: str, content_type: str) -> str:
    """Upload to Azure Blob Storage."""
    from azure.storage.blob import BlobServiceClient, ContentSettings

    connection_string = current_app.config.get('AZURE_STORAGE_CONNECTION_STRING', '')
    account_name = current_app.config.get('AZURE_STORAGE_ACCOUNT_NAME', '')
    account_key = current_app.config.get('AZURE_STORAGE_ACCOUNT_KEY', '')
    container = current_app.config.get('AZURE_STORAGE_CONTAINER', 'raksha-evidence')

    # Prefer connection string, fallback to account name + key
    if connection_string:
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    elif account_name and account_key:
        blob_service_client = BlobServiceClient(
            account_url=f"https://{account_name}.blob.core.windows.net",
            credential=account_key
        )
    else:
        raise ValueError("Azure Blob Storage not configured (need connection string or account name + key)")

    blob_name = f"evidence/{filename}"
    blob_client = blob_service_client.get_blob_client(container=container, blob=blob_name)

    # Upload with encryption (Microsoft-managed keys by default)
    content_settings = ContentSettings(content_type=content_type)
    blob_client.upload_blob(data, overwrite=True, content_settings=content_settings)

    # Return blob URL
    return blob_client.url


def _save_locally(data: bytes, filename: str) -> str:
    """Save file locally as fallback."""
    upload_dir = os.path.join(os.getcwd(), 'uploads', 'evidence')
    os.makedirs(upload_dir, exist_ok=True)
    # Sanitize: strip path separators and '..' to prevent traversal
    import re
    safe_name = re.sub(r'[/\\]', '_', filename)
    safe_name = safe_name.replace('..', '_')
    path = os.path.join(upload_dir, safe_name)
    with open(path, 'wb') as f:
        f.write(data)
    logger.info(f"File saved locally: {path}")
    return f"local://{path}"


def download_file(url: str) -> bytes:
    """Download file from Azure Blob Storage or local path."""
    if url.startswith('local://'):
        path = url[8:]
        # Prevent path traversal: resolve and verify it's within upload dir
        import os
        upload_dir = os.path.realpath(os.path.join(os.getcwd(), 'uploads', 'evidence'))
        real_path = os.path.realpath(path)
        if not real_path.lower().startswith(upload_dir.lower()):
            raise ValueError(f"Path traversal blocked: {path}")
        with open(real_path, 'rb') as f:
            return f.read()

    from azure.storage.blob import BlobServiceClient
    import re

    # Parse Azure Blob Storage URL
    # Format: https://{account}.blob.core.windows.net/{container}/{blob}
    match = re.match(r'https://(.+?)\.blob\.core\.windows\.net/(.+?)/(.+)', url)
    if not match:
        raise ValueError(f"Unrecognized URL format: {url}")

    account_name, container, blob_name = match.group(1), match.group(2), match.group(3)

    connection_string = current_app.config.get('AZURE_STORAGE_CONNECTION_STRING', '')
    account_key = current_app.config.get('AZURE_STORAGE_ACCOUNT_KEY', '')

    # Prefer connection string, fallback to account name + key
    if connection_string:
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    elif account_key:
        blob_service_client = BlobServiceClient(
            account_url=f"https://{account_name}.blob.core.windows.net",
            credential=account_key
        )
    else:
        raise ValueError("Azure Blob Storage credentials not configured")

    blob_client = blob_service_client.get_blob_client(container=container, blob=blob_name)
    download_stream = blob_client.download_blob()
    return download_stream.readall()
