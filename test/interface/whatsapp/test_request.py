import gc

from django.test import TestCase
from services.request.message_model import TextMessage

from test.fixtures.whatsapp_started_data import started_data
from test.interface.whatsapp.no_send import WhatsAppRequestNoSend


class WhatsAppRequestTest(TestCase):
    fixtures = ["test/fixtures/account_fixture.json"]

    def setUp(self):
        self.raw_data = started_data

    def tearDown(self):
        # ApiRecord.__del__ saves on GC; collect while this test's
        # transaction is still open.
        gc.collect()

    def test_record_request(self):
        instance = WhatsAppRequestNoSend(self.raw_data)
        self.assertFalse(instance.api_record.errors)
        self.assertEqual(len(instance.input_accounts), 1)
        self.assertEqual(len(instance.input_accounts[0].members), 1)
        self.assertEqual(len(instance.input_accounts[0].members[0].messages), 1)
        message = instance.input_accounts[0].members[0].messages[0]
        self.assertEqual(type(message), TextMessage)

        self.assertEqual(message.text, "started")  # type: ignore
        self.assertEqual(
            message.message_id, "wamid.HBgNNTIxNTU0OTQ2ODQzOBUC"
            "ABIYFjNFQjAxOEUxRDczOTRERkExMDIzODkA")
        self.assertEqual(message.timestamp, 1702960757)
