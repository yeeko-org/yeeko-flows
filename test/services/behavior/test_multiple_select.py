from django.test import TestCase

from infrastructure.box.factories import PieceFactory
from infrastructure.member.factories import (
    MemberAccountFactory, MemberFactory
)
from infrastructure.place.factories import AccountFactory, SpaceFactory
from infrastructure.talk.models import BuiltReply
from infrastructure.users.factories import UserFactory
from infrastructure.xtra.factories import ExtraFactory, FormatFactory
from services.behavior.multiple_select import MultipleSelectBehavior
from test.interface.whatsapp.no_send import WhatsAppResponseNoSend


class MultipleSelectTestBase(TestCase):
    def setUp(self):
        self.space = SpaceFactory()
        account = AccountFactory(space=self.space)
        member = MemberFactory(
            space=self.space, user=UserFactory(phone="5550000000"))
        self.sender = MemberAccountFactory(account=account, member=member)
        json_format = FormatFactory(name="json")
        self.extra = ExtraFactory(
            name="activities", space=self.space, format=json_format,
            flow=None, deleted=False)
        self.dest = PieceFactory(
            deleted=False, written=None, default_extra=None, behavior=None)
        self.response = WhatsAppResponseNoSend(
            sender=self.sender, platform_name="whatsapp")


class MultipleSelectBehaviorTest(MultipleSelectTestBase):
    def test_sends_flow_and_creates_built_reply(self):
        MultipleSelectBehavior(
            response=self.response,
            flow_id="123456",
            body="Elige actividades",
            extra="activities",
            dest_piece_pk=self.dest.pk,
            options=[
                {"value": "a", "label": "Opción A"},
                {"value": "b", "label": "Opción B"},
            ],
            min=1, max=2,
        )

        self.assertFalse(self.response.errors)
        self.assertEqual(len(self.response.message_list), 1)

        message = self.response.message_list[0]
        self.assertEqual(message["type"], "interactive")

        interactive = message["interactive"]
        self.assertEqual(interactive["type"], "flow")

        params = interactive["action"]["parameters"]
        self.assertEqual(params["flow_id"], "123456")
        self.assertEqual(params["flow_action"], "navigate")
        self.assertEqual(params["flow_message_version"], "3")

        data = params["flow_action_payload"]["data"]
        self.assertEqual(
            data["options"],
            [
                {"id": "a", "title": "Opción A"},
                {"id": "b", "title": "Opción B"},
            ],
        )
        self.assertEqual(data["flow_token"], params["flow_token"])

        built_reply = BuiltReply.objects.get(uuid=params["flow_token"])
        self.assertTrue(built_reply.is_for_write)
        self.assertEqual(built_reply.params["extra"], "activities")
        self.assertEqual(built_reply.params["dest_piece_pk"], self.dest.pk)
        self.assertEqual(built_reply.params["min"], 1)
        self.assertEqual(built_reply.params["max"], 2)

    def test_missing_required_param_adds_error(self):
        MultipleSelectBehavior(
            response=self.response,
            flow_id="123456",
            body="Elige",
            extra="activities",
            # dest_piece_pk missing
            options=[{"value": "a", "label": "A"}],
        )
        self.assertTrue(self.response.errors)
        self.assertEqual(self.response.message_list, [])

    def test_unknown_extra_adds_error(self):
        MultipleSelectBehavior(
            response=self.response,
            flow_id="123456",
            body="Elige",
            extra="does_not_exist",
            dest_piece_pk=self.dest.pk,
            options=[{"value": "a", "label": "A"}],
        )
        self.assertTrue(self.response.errors)
        self.assertEqual(self.response.message_list, [])


class MultipleSelectDependentListTest(MultipleSelectTestBase):
    """The dependent-list Flow on Meta declares its data keys; a key that
    does not travel breaks the form on the phone."""

    MAIN = [{"id": "cook", "title": "Cocina"},
            {"id": "special", "title": "Especializadas"}]
    DEPENDENT = [{"id": "keys", "title": "Llaves"}]

    def _send(self, **params) -> dict:
        MultipleSelectBehavior(
            response=self.response, flow_id="123456", body="Elige",
            extra="activities", dest_piece_pk=self.dest.pk, min=1,
            **params)
        if not self.response.message_list:
            return {}
        action = self.response.message_list[0]["interactive"]["action"]
        return action["parameters"]["flow_action_payload"]["data"]

    def test_dependent_list_sends_every_declared_key(self):
        data = self._send(
            options=self.MAIN, hint="Puedes elegir varias",
            dependent_options=self.DEPENDENT, dependent_label="¿Cuáles?",
            dependent_hint="Al menos una", gateway_option="special")

        self.assertFalse(self.response.errors)
        self.assertEqual(data["hint"], "Puedes elegir varias")
        self.assertEqual(data["options_esp"], self.DEPENDENT)
        self.assertEqual(data["label_esp"], "¿Cuáles?")
        self.assertEqual(data["hint_esp"], "Al menos una")
        self.assertIs(data["show_esp"], False)

        cook, special = data["options"]
        self.assertNotIn("on-select-action", cook)
        self.assertNotIn("on-unselect-action", cook)
        self.assertEqual(
            special["on-select-action"],
            {"name": "update_data", "payload": {"show_esp": True}})
        self.assertEqual(
            special["on-unselect-action"],
            {"name": "update_data", "payload": {"show_esp": False}})

    def test_without_dependent_params_data_keys_are_unchanged(self):
        data = self._send(options=self.MAIN)
        self.assertEqual(
            set(data),
            {"title", "label", "options", "min", "flow_token"})
        self.assertEqual(data["options"], self.MAIN)

    def test_gateway_not_among_options_adds_error_and_sends_nothing(self):
        self._send(options=self.MAIN, dependent_options=self.DEPENDENT,
                   gateway_option="missing")
        self.assertTrue(self.response.errors)
        self.assertEqual(self.response.message_list, [])
        self.assertFalse(BuiltReply.objects.exists())
