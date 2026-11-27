"""
تست واقعیِ بدون mock روی S3 شبیه‌سازی‌شده (moto). اگر moto نصب نباشد skip می‌شود:
    pip install "moto[s3]"
"""
import unittest

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

try:
    import boto3
    from moto import mock_aws
except ImportError:  # pragma: no cover
    mock_aws = None

from apps.filestore.models import StorageConfig
from apps.filestore.services import storage_for, test_connection
from apps.pedigree.models import DogMedia
from apps.pedigree.services.media import create_media_batch
from apps.pedigree.tests.factories import make_dog

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@unittest.skipIf(mock_aws is None, "moto نصب نیست")
class S3IntegrationTests(TestCase):
    def setUp(self):
        self.mock = mock_aws()
        self.mock.start()
        self.addCleanup(self.mock.stop)
        boto3.client("s3", region_name="us-east-1", aws_access_key_id="AK", aws_secret_access_key="SK") \
            .create_bucket(Bucket="bkt")
        self.cfg = StorageConfig.objects.create(
            name="moto", region_name="us-east-1", bucket_name="bkt",
            access_key_id="AK", secret_access_key="SK", key_prefix="pitman/",
        )

    def test_connection_upload_url_and_delete(self):
        ok, msg = test_connection(self.cfg)
        self.assertTrue(ok, msg)

        self.cfg.refresh_from_db()
        self.cfg.is_active = True
        self.cfg.save()

        dog = make_dog("D", "M")
        (m,) = create_media_batch(dog, files=[SimpleUploadedFile("a.jpg", PNG, content_type="image/jpeg")])
        self.assertEqual(m.storage_config_id, self.cfg.pk)

        s3 = boto3.client("s3", region_name="us-east-1", aws_access_key_id="AK", aws_secret_access_key="SK")
        key = f"pitman/{m.file.name}"
        self.assertEqual(s3.head_object(Bucket="bkt", Key=key)["ContentLength"], len(PNG))
        self.assertIn("bkt", m.display_url)
        self.assertIn("pitman/dogs/", m.display_url)

        m.delete()
        keys = [o["Key"] for o in s3.list_objects_v2(Bucket="bkt").get("Contents", [])]
        self.assertNotIn(key, keys)

    def test_wrong_credentials_or_bucket_reports_failure(self):
        bad = StorageConfig.objects.create(
            name="bad", region_name="us-east-1", bucket_name="no-such-bucket",
            access_key_id="AK", secret_access_key="SK",
        )
        ok, msg = test_connection(bad)
        self.assertFalse(ok)
        self.assertTrue(msg)
