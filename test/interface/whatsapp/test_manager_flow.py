import gc

from django.test import TestCase

from services.manager_flow import ManagerFlow
from test.fixtures.whatsapp_started_data import started_data
from test.interface.whatsapp.no_send import (
    WhatsAppRequestNoSend, WhatsAppResponseNoSend
)


class WhatsAppManagerFlowTest(TestCase):
    fixtures = ["test/fixtures/account_fixture.json"]

    def setUp(self):
        self.raw_data = started_data

    def tearDown(self):
        # ApiRecord.__del__ saves on GC; collect while this test's
        # transaction is still open.
        gc.collect()

    def test_record_request(self):

        manager_flow = ManagerFlow(
            self.raw_data,
            request_class=WhatsAppRequestNoSend,
            response_class=WhatsAppResponseNoSend
        )
        manager_flow()

        self.assertTrue(manager_flow.response_list)
