import os
import boto3
import datetime
from botocore.exceptions import ClientError
from bulk_index_sam_data import run_indexing
import logging

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def get_s3_client():
    """Create an S3 client using environment credentials."""
    return boto3.client(
        's3',
        aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY')
    )

def get_today_path():
    today = datetime.datetime.now()
    year = str(today.year)
    month = str(today.month)  # no zero padding
    day = str(today.day)      # no zero padding
    return f"JSON/{year}/{month}/{day}/"

def find_max_version(s3_client, bucket, prefix):
    """Find the max version number under the given prefix."""
    paginator = s3_client.get_paginator('list_objects_v2')
    max_version = -1
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get('Contents', []):
            key = obj['Key']
            # Expecting .../v<versionNumber>/...
            parts = key[len(prefix):].split('/')
            if len(parts) > 1 and parts[0].startswith('v'):
                try:
                    version = int(parts[0][1:])
                    if version > max_version:
                        max_version = version
                except ValueError:
                    continue
    return max_version if max_version != -1 else None

import tempfile

def download_json_files(s3_client, bucket, version_prefix):
    """Download all json files under version_prefix to a temp directory and return local paths."""
    temp_dir = tempfile.mkdtemp(prefix="s3_json_")
    i = 0
    local_paths = []
    paginator = s3_client.get_paginator('list_objects_v2')
    for page in paginator.paginate(Bucket=bucket, Prefix=version_prefix):
        for obj in page.get('Contents', []):
            key = obj['Key']
            if key.endswith('.json'):
                i+=1
                if i > 10:
                    break
                local_path = os.path.join(temp_dir, os.path.basename(key))
                s3_client.download_file(bucket, key, local_path)
                local_paths.append(local_path)
    return temp_dir


def main():
    """
    Main function to index data from S3. It checks for today's folder in the specified S3 bucket,
    determines the latest version of data available, downloads JSON files, and triggers the indexing process.
    If no data is found, appropriate log messages are generated. Handles AWS client errors gracefully.
    """
    bucket = os.environ.get('S3_BUCKET')
    s3_client = get_s3_client()
    today_prefix = get_today_path()
    try:
        # Check if today's folder exists
        response = s3_client.list_objects_v2(Bucket=bucket, Prefix=today_prefix, MaxKeys=1)
        if 'Contents' not in response:
            logger.info(f"No folder for today: {today_prefix}")
            return
        # Find max version
        max_version = find_max_version(s3_client, bucket, today_prefix)
        if max_version is None:
            logger.info(f"No version folders found for today: {today_prefix}")
            return
        version_prefix = f"{today_prefix}v{max_version}/"
        local_json_paths = download_json_files(s3_client, bucket, version_prefix)
        if local_json_paths:
            run_indexing(local_json_paths)
        else:
            logger.info(f"No JSON files found in {version_prefix}")
    except ClientError as e:
        logger.error(f"AWS error: {e}")
        return

if __name__ == "__main__":
    main()
