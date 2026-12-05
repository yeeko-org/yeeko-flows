"""`destination_find` with a single destination: a conditional one is
followed only while its rules hold; a default one is always followed.

Run:
    .venv/bin/python manage.py test test.services.processor --noinput
"""
from django.test import TestCase

from infrastructure.box.models import Destination
from infrastructure.member.factories import MemberFactory
from infrastructure.place.models import Space
from infrastructure.users.factories import UserFactory
from services.processor.destination_rules import (
    EndDestinationNotFound, destination_find)
from services.seeder.builder import FlowSeeder


class LoneDestinationTest(TestCase):
    fixtures = ["test/fixtures/account_fixture.json"]

    def setUp(self):
        space = Space.objects.get(pk=1)
        self.sdr = FlowSeeder(space, "toy", {"t": "Toy"})
        self.sdr.declare_extras([("ciudad", None)], classify_name="toy")
        self.origin = self.sdr.piece("t", "origin", "origin")
        self.end = self.sdr.piece("t", "end", "end")
        self.member = MemberFactory(
            space=space, user=UserFactory(phone="5215500000081"))

    def _find(self, **kwargs):
        return destination_find(
            Destination.objects.filter(piece=self.origin), self.member,
            "whatsapp", **kwargs)

    def test_conditional_is_followed_when_its_rules_hold(self):
        dest = self.sdr.link(self.origin, self.end, when={"ciudad": "cdmx"})
        self.member.add_extra_value(self.sdr.extras["ciudad"], "cdmx")

        self.assertEqual(self._find(), dest)

    def test_conditional_is_not_followed_when_its_rules_fail(self):
        self.sdr.link(self.origin, self.end, when={"ciudad": "cdmx"})
        self.member.add_extra_value(self.sdr.extras["ciudad"], "puebla")

        self.assertIsNone(self._find(raise_exception=False))
        with self.assertRaises(EndDestinationNotFound):
            self._find()

    def test_default_is_followed_without_rules(self):
        dest = self.sdr.link(self.origin, self.end)

        self.assertEqual(self._find(), dest)
