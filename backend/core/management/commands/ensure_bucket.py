import json
import time

from botocore.exceptions import ClientError, EndpointConnectionError
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the local MinIO bucket and allow anonymous reads of its objects."

    def handle(self, *args, **options):
        if not (settings.S3_ENDPOINT_URL and settings.S3_MANAGE_BUCKET):
            self.stdout.write("The image bucket is managed elsewhere.")
            return
        client = default_storage.connection.meta.client
        name = settings.S3_BUCKET
        self._wait_until_up(client)
        try:
            client.head_bucket(Bucket=name)
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
                raise
            client.create_bucket(Bucket=name)
        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{name}/*"],
                }
            ],
        }
        client.put_bucket_policy(Bucket=name, Policy=json.dumps(policy))
        self.stdout.write(f"Bucket '{name}' is ready.")

    def _wait_until_up(self, client, attempts=30):
        for attempt in range(1, attempts + 1):
            try:
                client.list_buckets()
                return
            except EndpointConnectionError:
                if attempt == attempts:
                    raise
                time.sleep(1)
