"""Tests de calcula_tabulador (D5): regla max, margen $100, piso del salario
mínimo y degradación sin imagen. Sin red: no hay PNGs en assets/tablas, así
que la rama "bajo" registra el faltante de imagen en vez de subir un Media a
WhatsApp.

Correr: .venv/bin/python manage.py test projects.caceh
"""
from django.core.management import call_command

from infrastructure.box.models import Fragment
from infrastructure.place.factories import AccountFactory

from projects.caceh.behaviors.calcula_tabulador import (
    CalculaTabuladorBehavior,
)
from projects.caceh.tests.test_behaviors import (
    CacehBehaviorTestBase, StubResponse,
)


class CalculaTabuladorTestCase(CacehBehaviorTestBase):
    def setUp(self):
        super().setUp()
        self.account = AccountFactory(space=self.space)
        self.response = StubResponse(
            self.member, self.space, account=self.account)
        self._extra("actividades", self.fmt_json)
        for name in ("salario_diario", "salario_sugerido", "salario_bajo"):
            self._extra(name)

    def test_max_de_los_items_y_salario_bajo(self):
        self._set("actividades", ["limpieza_general", "adultos_mayores"])
        self._set("salario_diario", "500.0")

        CalculaTabuladorBehavior(self.response)

        data = self._data()
        self.assertEqual(data["salario_sugerido"], "904")
        self.assertEqual(data["salario_bajo"], "si")
        # Sin PNG en assets/tablas: degrada con error, sin romper el turno.
        self.assertTrue(any(
            e.get("imagen") == "tabulador_904" for e in self.response.errors))
        self.assertEqual(self.response.media_messages, [])

    def test_dentro_del_margen_no_avisa(self):
        # 350 = 450 - 100 exactos: el margen es inclusivo (no avisa).
        self._set("actividades", ["lavado_planchado"])
        self._set("salario_diario", "350.0")

        CalculaTabuladorBehavior(self.response)

        data = self._data()
        self.assertEqual(data["salario_sugerido"], "450")
        self.assertEqual(data["salario_bajo"], "no")
        self.assertEqual(self.response.errors, [])

    def test_salario_arriba_del_sugerido_silencio(self):
        self._set("actividades", ["chofer"])  # 800
        self._set("salario_diario", "900.0")

        CalculaTabuladorBehavior(self.response)

        self.assertEqual(self._data()["salario_bajo"], "no")

    def test_limpieza_general_avisa_debajo_del_minimo(self):
        # 342.47 - 100 dejaría pasar 300: el mínimo legal es el piso.
        self._set("actividades", ["limpieza_general"])
        self._set("salario_diario", "300.0")

        CalculaTabuladorBehavior(self.response)

        data = self._data()
        self.assertEqual(data["salario_sugerido"], "342.47")
        self.assertEqual(data["salario_bajo"], "si")

    def test_limpieza_general_en_el_minimo_no_avisa(self):
        self._set("actividades", ["limpieza_general"])
        self._set("salario_diario", "342.47")

        CalculaTabuladorBehavior(self.response)

        self.assertEqual(self._data()["salario_bajo"], "no")

    def test_sin_actividades_compara_contra_el_minimo(self):
        self._set("actividades", [])
        self._set("salario_diario", "300.0")

        CalculaTabuladorBehavior(self.response)

        data = self._data()
        self.assertEqual(data["salario_bajo"], "si")
        self.assertEqual(data["salario_sugerido"], "342.47")

    def test_sin_salario_diario_error_y_no_avisa(self):
        self._set("actividades", ["adultos_mayores"])

        CalculaTabuladorBehavior(self.response)

        data = self._data()
        self.assertEqual(data["salario_bajo"], "no")
        self.assertTrue(any(
            "salario_diario" in e.get("message", "")
            for e in self.response.errors))

    def test_titulos_respetan_limite_checkbox(self):
        # Meta corta cada CheckboxGroup en 20 opciones, el título en 30, la
        # descripción en 300 y la etiqueta de la lista en 30; vale para las
        # dos listas del Flow. Se lee lo sembrado, que es lo que viaja.
        call_command("seed_flow", space=self.space.pk)
        params = Fragment.objects.get(
            piece__name="d_actividades",
            piece__crate__flow__space=self.space,
            fragment_type="behavior").addl_params
        for lista, etiqueta in (("options", "label"),
                                ("dependent_options", "dependent_label")):
            self.assertLessEqual(len(params[etiqueta]), 30, etiqueta)
            self.assertLessEqual(len(params[lista]), 20, lista)
            for opcion in params[lista]:
                self.assertLessEqual(len(opcion["title"]), 30, opcion["id"])
                self.assertLessEqual(
                    len(opcion.get("description", "")), 300, opcion["id"])
