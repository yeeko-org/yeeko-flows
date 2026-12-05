import copy
import gc
import json
from unittest import mock

from django.conf import settings
from django.test import TestCase, Client
from django.urls import reverse
from infrastructure.member.models import Member, MemberAccount
from infrastructure.place.models import Account

from infrastructure.users.models import User

from test.fixtures.fake_contact import FAKE_PHONE
from test.fixtures.whatsapp_started_data import started_data
from test.interface.whatsapp.no_send import (
    WhatsAppRequestNoSend, WhatsAppResponseNoSend
)


# The view hard-wires the real classes, which call Graph API (mark as
# read, send); swap them where the view looks them up.
@mock.patch.multiple(
    "presentation.webhook.whatsapp",
    WhatsAppRequest=WhatsAppRequestNoSend,
    WhatsAppResponse=WhatsAppResponseNoSend,
)
class WebhookWhastAppTest(TestCase):
    fixtures = ["test/fixtures/account_fixture.json"]

    def setUp(self):
        self.client = Client()

    def tearDown(self):
        # ApiRecord.__del__ saves on GC; collect while this test's
        # transaction is still open.
        gc.collect()

    def test_get_subscribe(self):
        verify_token = getattr(settings, "WEBHOOK_TOKEN_WHATSAPP")

        self.assertIsNotNone(
            verify_token, "WEBHOOK_TOKEN_WHATSAPP no debe ser None"
        )
        challenge = "test_challenge"

        url = reverse('webhook_meta_whatsapp')
        url += (
            f"?hub.mode=subscribe&hub.challenge={challenge}&"
            f"hub.verify_token={verify_token}"
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"test_challenge")

    def test_post_started(self):
        data = copy.deepcopy(started_data)
        url = reverse('webhook_meta_whatsapp')

        response = self.client.post(
            url, data=json.dumps(data), content_type="application/json"
        )

        self.assertEqual(response.status_code, 200)

        # The account is resolved by metadata.phone_number_id, not by
        # the entry id (that is the WABA).
        account = Account.objects.get(pid="103571329211620")

        self.assertTrue(User.objects.filter(phone=FAKE_PHONE).exists())
        self.assertTrue(Member.objects.filter(
            user__phone=FAKE_PHONE, space=account.space
        ).exists())
        self.assertTrue(MemberAccount.objects.filter(
            member__user__phone=FAKE_PHONE, account=account
        ).exists())
