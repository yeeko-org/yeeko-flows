from django.test import TestCase

from infrastructure.member.factories import (
    MemberAccountFactory, MemberFactory
)
from infrastructure.place.models import Account
from infrastructure.users.factories import UserFactory

from test.fixtures.fake_contact import FAKE_PHONE_NO_1
from test.interface.whatsapp.no_send import WhatsAppResponseNoSend


class WhatsAppResponseTest(TestCase):
    fixtures = ["test/fixtures/account_fixture.json"]

    def setUp(self):
        self.sender_uid = FAKE_PHONE_NO_1
        account = Account.objects.get(pid="103571329211620")
        member = MemberFactory(
            space=account.space, user=UserFactory(phone=self.sender_uid))
        self.member = MemberAccountFactory(
            account=account, member=member, uid=self.sender_uid)
        self.message = "Test message"

    def _response(self):
        return WhatsAppResponseNoSend(
            sender=self.member, platform_name="whatsapp")

    def test_text_to_data(self):
        expected_data = {
            "messaging_product": "whatsapp",
            "to": self.sender_uid,
            "type": "text",
            "text": {"body": self.message},
            "_fragment_id": None,
        }
        self.assertEqual(
            self._response().text_to_data(self.message), expected_data)

    def test_add_message(self):
        whatsapp_response = self._response()
        self.assertEqual(whatsapp_response.message_list, [])
        whatsapp_response.message_text(self.message)
        self.assertFalse(whatsapp_response.errors)
        self.assertEqual(len(whatsapp_response.message_list), 1)
        message_data = whatsapp_response.message_list[0]
        self.assertEqual(message_data["to"], self.sender_uid)
        self.assertEqual(message_data["text"]["body"], self.message)
