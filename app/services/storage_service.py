import logging
import os
from flask import current_app

logger = logging.getLogger(__name__)


def upload_file(data: bytes, filename: str, content_type: str = 'application/octet-stream') -> str | None:
    """
    Upload file to S3. Falls back to local storage if S3 is unavailable.
    Returns the file URL or local path.
    """
    try:
        return _upload_to_s3(data, filename, content_type)
    except Exception as e:
        logger.warning(f"S3 upload failed, using local fallback: {e}")
        return _save_locally(data, filename)


def _upload_to_s3(data: bytes, filename: str, content_type: str) -> str:
    """Upload to AWS S3."""
    import boto3

    bucket = current_app.config.get('AWS_S3_BUCKET', '')
    region = current_app.config.get('AWS_REGION', 'ap-south-1')

    if not bucket:
        raise ValueError("S3 bucket not configured")

    s3 = boto3.client(
        's3',
        aws_access_key_id=current_app.config.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=current_app.config.get('AWS_SECRET_ACCESS_KEY'),
        region_name=region,
    )
    key = f"evidence/{filename}"
    s3.put_object(
        Bucket=bucket, Key=key, Body=data, ContentType=content_type,
        ServerSideEncryption='AES256',  # Enable server-side encryption
        ACL='private',  # Ensure evidence files are not publicly accessible
    )
    return f"https://{bucket}.s3.{region}.amazonaws.com/{key}"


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
    """Download file from S3 or local path."""
    if url.startswith('local://'):
        path = url[8:]
        # Prevent path traversal: resolve and verify it's within upload dir
        import os
        upload_dir = os.path.realpath(os.path.join(os.getcwd(), 'uploads', 'evidence'))
        real_path = os.path.realpath(path)
        if not real_path.startswith(upload_dir):
            raise ValueError(f"Path traversal blocked: {path}")
        with open(real_path, 'rb') as f:
            return f.read()

    import boto3
    import re

    # Parse S3 URL
    match = re.match(r'https://(.+?)\.s3\.(.+?)\.amazonaws\.com/(.+)', url)
    if not match:
        raise ValueError(f"Unrecognized URL format: {url}")

    bucket, region, key = match.group(1), match.group(2), match.group(3)
    s3 = boto3.client(
        's3',
        aws_access_key_id=current_app.config.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=current_app.config.get('AWS_SECRET_ACCESS_KEY'),
        region_name=region,
    )
    resp = s3.get_object(Bucket=bucket, Key=key)
    return resp['Body'].read()
