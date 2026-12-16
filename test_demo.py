from importlib.util import find_spec
import unittest
from unittest.mock import patch

import demo


class DemoTest(unittest.TestCase):
    def test_report(self):
        payload = demo.report()
        self.assertEqual(payload, b"""event_id,event_date,ticketing_cents,concessions_cents,merchandise_cents,net_cents,members,points
HL-01,2026-06-01,12000,1750,2400,16150,2,120
HL-02,2026-06-02,9000,1900,0,10900,1,90
""")

    @unittest.skipUnless(find_spec("azure"), "install azure.txt for upload tests")
    @patch("azure.identity.DefaultAzureCredential")
    @patch("azure.storage.blob.BlobClient")
    def test_gold_only(self, client, credential):
        payload = demo.report()
        demo.upload("example123", "private", payload)
        credential.assert_called_once_with()
        client.assert_called_once_with(
            account_url="https://example123.blob.core.windows.net",
            container_name="private",
            blob_name="gold/event_summary.csv",
            credential=credential.return_value.__enter__.return_value,
        )
        blob = client.return_value.__enter__.return_value
        blob.upload_blob.assert_called_once_with(payload, overwrite=False)
