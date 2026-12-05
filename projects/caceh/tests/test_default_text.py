"""Qué pasa con un texto que el flujo no espera (behavior `default_text`).

Antes de sembrarlo, cualquier mensaje escrito fuera de guion producía silencio
absoluto —el bot no contestaba ni «Hola» tras terminar un contrato—. Lo que se
prueba aquí es que el aviso sale y, sobre todo, que **no deja varada** a la
persona: el motor ubica la conversación por la última salida con fragmento, así
que repetir la pieza pendiente es lo que conserva el contexto.

Correr:
    .venv/bin/python manage.py test \
        projects.caceh.tests.test_default_text --noinput
"""
import gc

from django.core.management import call_command
from django.test import TestCase

from infrastructure.box.models import Fragment
from infrastructure.place.models import Space
from infrastructure.xtra.models import Format
from projects.caceh.flow_driver import FlowDriver, gemini_fake, media_offline
from projects.caceh.tests.seed_titles import title_of

WA_ID = "5215500000021"


class DefaultTextTest(TestCase):
    # Space 1 + Account (pid 103571329211620) + Platform whatsapp.
    fixtures = ["test/fixtures/account_fixture.json"]

    @classmethod
    def setUpTestData(cls):
        cls.space = Space.objects.get(pk=1)
        Format.objects.get_or_create(name="json")
        Format.objects.get_or_create(name="int")
        call_command("seed_flow", space=cls.space.pk)

    def setUp(self):
        cm = media_offline()
        cm.__enter__()
        self.addCleanup(cm.__exit__, None, None, None)
        self.d = FlowDriver(WA_ID)

    def tearDown(self):
        gc.collect()

    @staticmethod
    def _hasta_resumen(d: FlowDriver, operador: str = "empleadora",
                       tipo: str = "planta", modo: str = "En efectivo"):
        d.send("hola")
        d.tap(title_of("a_quien_eres", operador=operador))
        d.send("Marcela Ruiz Soto")     # gemini fake: datos canónicos
        d.send("Juana Pérez López")
        if operador == "empleadora":
            d.tap(title_of("a_tipo_empleadora", tipo_contrato=tipo))
        else:
            d.tap(title_of("a_mayor_edad", mayor_edad="si"))
            if tipo == "planta":
                d.tap(title_of("a_num_empleadoras", "a_duerme"))
                d.tap(title_of("a_duerme", tipo_contrato="planta"))
            else:
                d.tap(title_of("a_num_empleadoras",
                               tipo_contrato="entrada_salida"))
        # Cada captura responde con su recap y la siguiente pregunta en el
        # mismo envío: no hay botón de confirmar.
        d.send("jornada")
        if tipo == "entrada_salida":
            d.send("descanso")
        d.tap(title_of("c_relacion_previa", "c_pago_abierta"))
        d.send("2500 a la semana")
        d.tap(modo)
        d.send("domicilio")
        d.submit_form(["limpieza_general", "lavado_planchado"])
        assert d.at_piece() == "e_resumen", d.at_piece()

    def test_texto_fuera_de_guion_repite_la_pregunta_pendiente(self):
        d = self.d
        d.send("hola")                   # sin historial: dispara `start`
        self.assertEqual(d.at_piece(), "a_quien_eres")

        d.send("¿esto cuánto cuesta?")
        self.assertIn("No entendí", " ".join(d.bot_texts()))
        # La pieza pendiente se repite, así que sigue siendo el contexto.
        self.assertEqual(d.at_piece(), "a_quien_eres")

        # Y por eso el botón se puede seguir contestando por texto.
        d.tap("Trabajadora")
        self.assertEqual(d.at_piece(), "a_nombre_operador")

    def test_una_captura_de_texto_libre_no_llega_al_default_text(self):
        """Sobre una unidad de captura el texto es suyo aunque sea «Hola»:
        la unidad repregunta en vez de dejarlo caer a `default_text`."""
        d = self.d
        with gemini_fake():
            d.send("hola")
            d.tap("Trabajadora")
            self.assertEqual(d.at_piece(), "a_nombre_operador")

            d.send("Hola")
        self.assertNotIn("No entendí", " ".join(d.bot_texts()))
        self.assertEqual(d.bot_texts(),
                         ["Por favor, escribe también tus dos apellidos."])
        self.assertEqual(d.at_piece(), "a_nombre_operador")
        self.assertEqual(d.at_slot(), "reask")

    def test_texto_sin_context_id_sigue_capturando(self):
        """WhatsApp solo manda `context` si la persona cita el mensaje del bot;
        lo normal es escribir sin citar. La captura debe funcionar igual."""
        d = self.d
        with gemini_fake():
            d.send("hola")
            d.tap("Trabajadora")
            self.assertEqual(d.at_piece(), "a_nombre_operador")

            d.send("Juana Pérez López", with_context=False)
        self.assertNotIn("No entendí", " ".join(d.bot_texts()))
        self.assertEqual(d.extras().get("operador_nombre"),
                         "Juana Pérez López")
        self.assertEqual(d.at_piece(), "a_nombre_contraparte")

    def test_texto_tras_la_despedida_reofrece_empezar_otro(self):
        """El caso del correo de Fósforo: terminado un contrato, «Hola» ya no
        cae en el vacío — llega la despedida y con ella su botón, sin el
        aviso de «No entendí»: casi nadie la había visto antes."""
        d = self.d
        with gemini_fake():
            self._hasta_resumen(d)
            d.send("Todo correcto")
            self.assertEqual(d.at_piece(), "e_seguro_social")

            d.send("Hola")
            self.assertNotIn("No entendí", " ".join(d.bot_texts()))
            self.assertEqual(self._piezas(d.last_turn), ["e_despedida"])
            self.assertEqual(d.at_piece(), "e_despedida")

            d.tap("Crear otro contrato")
            self.assertIn("Dignas firma", " ".join(d.bot_texts()))
            self.assertEqual(d.at_piece(), "a_quien_eres")
            self.assertNotIn("tipo_contrato", d.extras())

    @staticmethod
    def _piezas(turn: list[dict]) -> list:
        return [Fragment.objects.get(pk=m["_fragment_id"]).piece.name
                if m.get("_fragment_id") else None for m in turn]

    def test_resumen_dice_la_modalidad_en_palabras(self):
        d = self.d
        with gemini_fake():
            self._hasta_resumen(d)
        resumen = d.bot_texts()[-1]
        self.assertEqual(self._piezas(d.last_turn)[-1], "e_resumen")
        self.assertIn("Contrato de planta", resumen)
        self.assertNotIn("Contrato planta", resumen)
        self.assertIn("💵 $2,500 a la semana, pago en efectivo", resumen)
        self.assertNotIn("{{", resumen)

    def test_ambas_se_guarda_y_el_resumen_lo_dice(self):
        d = self.d
        with gemini_fake():
            self._hasta_resumen(d, modo="Ambas")
        self.assertEqual(d.extras().get("modo_pago"), "mixto")
        self.assertIn("pago en efectivo o por transferencia",
                      d.bot_texts()[-1])

    def test_cierre_seguro_social_y_despedida_segun_quien_firma(self):
        """El PDF llega con su pie y le sigue lo del IMSS. La despedida con
        su botón cierra la pantalla solo de la trabajadora de entrada por
        salida (puede tener otras empleadoras); los demás terminan en lo del
        IMSS. Un «Hola» posterior trae solo la despedida a todos: ni el aviso
        de «No entendí», ni lo del IMSS, ni el documento."""
        casos = [
            ("trabajadora", "entrada_salida", True),
            ("trabajadora", "planta", False),
            ("empleadora", "entrada_salida", False),
            ("empleadora", "planta", False),
        ]
        for n, (operador, tipo, con_despedida) in enumerate(casos):
            with self.subTest(operador=operador, tipo=tipo), gemini_fake():
                d = FlowDriver(f"52155000003{n}")
                self._hasta_resumen(d, operador, tipo)
                d.send("Todo correcto")
                documento = d.last_turn[0]
                self.assertEqual(documento["type"], "document")
                self.assertIn("Imprímanlo dos veces y fírmenlo",
                              documento["document"].get("caption", ""))
                piezas = ["e_entrega_pdf", "e_seguro_social"]
                if con_despedida:
                    piezas.append("e_despedida")
                self.assertEqual(self._piezas(d.last_turn), piezas)

                d.send("Hola")
                self.assertEqual(self._piezas(d.last_turn), ["e_despedida"])
                self.assertNotIn("No entendí", " ".join(d.bot_texts()))
                self.assertEqual(d.bot_buttons(), ["Crear otro contrato"])
                self.assertEqual(d.at_piece(), "e_despedida")
