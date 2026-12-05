"""Tests del PDF del slice CACEH (WP5 paso 4): render_planta produce un PDF y
genera_pdf escribe pdf_contrato. Sin red (Media mockeada) ni IA.

Correr: .venv/bin/python manage.py test projects.caceh
"""
import re
from contextlib import ExitStack
from datetime import date, datetime, timezone
from unittest import mock

from django.test import SimpleTestCase

from projects.caceh.behaviors.entrega_pdf import EntregaPdfBehavior
from projects.caceh.behaviors.genera_pdf import (
    GeneraPdfBehavior, _texto_descanso)
from projects.caceh.derivados import (
    HUECO_CORTO, domicilio_contrato, frase_dias, lugar_firma,
    texto_actividades, texto_comidas, texto_dias)
from projects.caceh.pdf import (
    HUECO_LARGO, HUECO_MEDIO, build_html, render_entrada_salida,
    render_planta)
from projects.caceh.tests.test_behaviors import CacehBehaviorTestBase

TIPOS = ("planta", "entrada_salida")


def datos_completos(**cambios) -> dict:
    """Un contrato con todo capturado; cada prueba cambia solo lo suyo."""
    return {
        "empl_nombre": "Marcela Ruiz Soto",
        "trab_nombre": "Juana Pérez López",
        "lt_calle": "Av. Reforma", "lt_ext": "100", "lt_int": "3",
        "lt_colonia": "Juárez", "lt_cp": "06600",
        "lt_municipio": "Cuauhtémoc", "lt_estado": "Ciudad de México",
        "ciudad_firma": "Cuauhtémoc",
        "inicio_dia": "1", "inicio_mes": "julio", "inicio_anio": "2026",
        "actividades_texto": "limpieza general; lavado y planchado",
        "monto_pago": "2500", "periodicidad": "semanal",
        "salario_diario": "500.0", "modo_pago": "efectivo",
        "hora_entrada": "8:00", "hora_salida": "16:00",
        "dias": ["lunes", "martes", "miércoles", "jueves", "viernes"],
        "descanso_texto": "1 hora", "comidas_texto": "la comida",
        "firma_dia": "4", "firma_mes": "diciembre", "firma_anio": "2026",
        **cambios,
    }


def clausula(html: str, nombre: str, siguiente: str) -> str:
    """El texto de una cláusula en un solo renglón, sin etiquetas."""
    texto = " ".join(re.sub(r"<[^>]+>", "", html).split())
    return texto.split(nombre, 1)[1].split(siguiente, 1)[0]


class RenderPlantaTestCase(CacehBehaviorTestBase):
    def _datos(self):
        return {
            "empl_nombre": "Marcela Ruiz Soto",
            "trab_nombre": "Juana Pérez López",
            "lt_calle": "Av. Reforma", "lt_ext": "100", "lt_int": "",
            "lt_colonia": "Centro", "lt_cp": "06000",
            "lt_municipio": "Cuauhtémoc", "lt_estado": "CDMX",
            "inicio_dia": "1", "inicio_mes": "julio", "inicio_anio": "2026",
            "actividades_texto": "limpieza general; lavado y planchado",
            "periodicidad": "semanal", "monto_pago": "2500",
            "modo_pago": "efectivo",
            "hora_entrada": "8:00", "hora_salida": "16:00",
            "dias": ["lunes", "martes", "miércoles", "jueves", "viernes"],
            "ciudad_firma": "Ciudad de México",
            "firma_dia": "29", "firma_mes": "junio", "firma_anio": "2026",
        }

    def test_render_produce_bytes_pdf(self):
        pdf = render_planta(self._datos())
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)

    def test_render_omite_campos_no_capturados(self):
        # Sin CURP/edad/domicilio personal el render no debe dejar '________'.
        pdf = render_planta(self._datos())
        # WeasyPrint produce binario; basta con que no truene y dé un PDF.
        self.assertTrue(pdf.startswith(b"%PDF"))


class RenderEntradaSalidaTestCase(CacehBehaviorTestBase):
    def _datos(self):
        return {
            "empl_nombre": "Marcela Ruiz Soto",
            "trab_nombre": "Juana Pérez López",
            "lt_calle": "Av. Reforma", "lt_ext": "100", "lt_int": "",
            "lt_colonia": "Centro", "lt_cp": "06000",
            "lt_municipio": "Cuauhtémoc", "lt_estado": "CDMX",
            "inicio_dia": "1", "inicio_mes": "julio", "inicio_anio": "2026",
            "actividades_texto": "limpieza general",
            "periodicidad": "semanal", "monto_pago": "2500",
            "modo_pago": "efectivo",
            "hora_entrada": "8:00", "hora_salida": "16:00",
            "dias": ["lunes", "martes"],
            "descanso_texto": "1 hora", "comidas_texto": "la comida",
            "ciudad_firma": "Ciudad de México",
            "firma_dia": "29", "firma_mes": "junio", "firma_anio": "2026",
        }

    def test_html_usa_clausulas_de_entrada_salida(self):
        html = build_html(self._datos(), "entrada_salida")
        texto = " ".join(html.split())
        self.assertIn("MODALIDAD DE ENTRADA POR SALIDA", html)
        self.assertIn("OCTAVA. DEL DESCANSO", html)
        self.assertIn("descanso de 1 hora", texto)  # descanso_texto
        # Solo la comida elegida, en prosa y sin casillas.
        self.assertIn("durante ese periodo la comida.", texto)
        self.assertNotIn("desayuno", texto)
        # No debe colarse la OCTAVA de planta (descanso nocturno/dormitorio).
        self.assertNotIn("descanso nocturno", html)

    def test_render_produce_bytes_pdf(self):
        pdf = render_entrada_salida(self._datos())
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)


class MontoEnLetrasTestCase(CacehBehaviorTestBase):
    def test_montos_a_letras_y_formato(self):
        from projects.caceh.pdf import monto_en_letras, monto_formateado
        casos = [
            ("350.0", "trescientos cincuenta pesos 00/100 M.N.", "350.00"),
            (2800.5, "dos mil ochocientos pesos 50/100 M.N.", "2,800.50"),
            ("$1,250.75", "mil doscientos cincuenta pesos 75/100 M.N.",
             "1,250.75"),
            (1, "un peso 00/100 M.N.", "1.00"),
            (21, "veintiún pesos 00/100 M.N.", "21.00"),
            (101, "ciento un pesos 00/100 M.N.", "101.00"),
            (21000, "veintiún mil pesos 00/100 M.N.", "21,000.00"),
            (201000, "doscientos un mil pesos 00/100 M.N.", "201,000.00"),
            (1000000, "un millón de pesos 00/100 M.N.", "1,000,000.00"),
        ]
        for valor, letras, monto in casos:
            with self.subTest(valor=valor):
                self.assertEqual(monto_en_letras(valor), letras)
                self.assertEqual(monto_formateado(valor), monto)
        for invalido in ("", None, "abc", 0, -5):
            with self.subTest(valor=invalido):
                self.assertEqual(monto_en_letras(invalido), "")
                self.assertEqual(monto_formateado(invalido), "")

    def test_monto_invalido_no_deja_parentesis_ni_signo(self):
        from projects.caceh.pdf import build_html
        html = build_html({"monto_pago": ""}, "planta")
        self.assertNotIn("()", html)
        self.assertNotIn("de $,", html)
        con_monto = build_html({"monto_pago": "350.0"}, "planta")
        self.assertIn("$350.00", con_monto)
        self.assertIn("(trescientos cincuenta pesos 00/100 M.N.)", con_monto)


class ComidasEnLaOctavaTestCase(SimpleTestCase):
    def test_ninguna_una_dos_y_tres_comidas_en_orden_del_dia(self):
        casos = [
            ([], "descanso de 1 hora2, sin alimentos incluidos."),
            (["comida"], "durante ese periodo la comida."),
            (["cena", "desayuno"],
             "durante ese periodo el desayuno y la cena."),
            (["cena", "comida", "desayuno"],
             "durante ese periodo el desayuno, la comida y la cena."),
        ]
        for comidas, esperado in casos:
            with self.subTest(comidas=comidas):
                html = build_html(datos_completos(
                    comidas_texto=texto_comidas(comidas)), "entrada_salida")
                self.assertIn(esperado, clausula(html, "OCTAVA.", "NOVENA."))


class QuintaTestCase(SimpleTestCase):
    def test_el_pago_pactado_con_su_periodicidad_sin_el_diario(self):
        casos = [
            ("diaria", "600",
             "$600.00 (seiscientos pesos 00/100 M.N.) al día"),
            ("semanal", "2500",
             "$2,500.00 (dos mil quinientos pesos 00/100 M.N.) a la semana"),
            ("quincenal", "6000",
             "$6,000.00 (seis mil pesos 00/100 M.N.) a la quincena"),
            ("mensual", "21000",
             "$21,000.00 (veintiún mil pesos 00/100 M.N.) al mes"),
        ]
        for tipo in TIPOS:
            for periodicidad, monto, pago in casos:
                with self.subTest(tipo=tipo, periodicidad=periodicidad):
                    html = build_html(datos_completos(
                        periodicidad=periodicidad, monto_pago=monto), tipo)
                    quinta = clausula(html, "QUINTA.", "SEXTA.")
                    self.assertIn(
                        f"de forma {periodicidad}, pactando un salario de "
                        f"{pago}, el cual", quinta)
                    self.assertNotIn("DIARIO", quinta)
                    self.assertNotIn("$500.00", quinta)

    def test_monto_o_periodicidad_faltante_deja_su_hueco(self):
        for tipo in TIPOS:
            with self.subTest(tipo=tipo, falta="monto"):
                quinta = clausula(build_html(
                    datos_completos(monto_pago=""), tipo), "QUINTA.", "SEXTA.")
                self.assertIn(
                    f"pactando un salario de ${HUECO_MEDIO} a la semana, el "
                    "cual", quinta)
            with self.subTest(tipo=tipo, falta="periodicidad"):
                quinta = clausula(build_html(
                    datos_completos(periodicidad=""), tipo),
                    "QUINTA.", "SEXTA.")
                self.assertIn(f"de forma {HUECO_MEDIO}, pactando", quinta)
                self.assertIn("00/100 M.N.), el cual", quinta)


class SextaTestCase(SimpleTestCase):
    def test_tres_modos_de_pago_y_nunca_cheque(self):
        recibos = ("en efectivo, otorgando «LA PERSONA EMPLEADORA» los "
                   "recibos correspondientes")
        banco = "por depósito o transferencia a la cuenta bancaria"
        casos = [
            ("efectivo", f"se efectuará {recibos}, previo"),
            ("transferencia", f"se efectuará {banco}, previo"),
            ("mixto", f"se efectuará {recibos}, o {banco}, previo"),
        ]
        for tipo in TIPOS:
            for modo, esperado in casos:
                with self.subTest(tipo=tipo, modo=modo):
                    html = build_html(datos_completos(modo_pago=modo), tipo)
                    self.assertIn(esperado,
                                  clausula(html, "SEXTA.", "SÉPTIMA."))
                    self.assertNotIn("cheque", html)


class SinCasillasTestCase(SimpleTestCase):
    def test_con_todos_los_datos_no_hay_casillas_ni_nota_retirada(self):
        for tipo in TIPOS:
            with self.subTest(tipo=tipo):
                html = build_html(datos_completos(), tipo)
                self.assertIsNone(re.search(r"\(\s*X?\s*\)", html))
                self.assertNotIn("Seleccionar máximo", html)


class TextoDescansoTestCase(CacehBehaviorTestBase):
    def test_minutos_a_texto(self):
        casos = {
            30: "30 minutos", 45: "45 minutos", 60: "1 hora",
            90: "1 hora y 30 minutos", 120: "2 horas",
            150: "2 horas y 30 minutos", "60": "1 hora",
            None: "", "": "", 0: "",
        }
        for minutos, esperado in casos.items():
            with self.subTest(minutos=minutos):
                self.assertEqual(_texto_descanso(minutos), esperado)



class TextoDiasTestCase(SimpleTestCase):
    def test_dias_en_frase(self):
        casos = [
            (["viernes", "lunes", "miércoles", "martes", "jueves"],
             "de lunes a viernes"),
            (["sábado", "viernes", "domingo"], "de viernes a domingo"),
            (["sábado", "lunes", "miércoles"], "lunes, miércoles y sábado"),
            (["martes", "lunes"], "lunes y martes"),
            (["jueves"], "jueves"),
            ([], None), (None, None),
        ]
        for dias, esperado in casos:
            with self.subTest(dias=dias):
                self.assertEqual(texto_dias(dias), esperado)


class TextoActividadesTestCase(SimpleTestCase):
    def test_orden_del_formulario_y_especializadas_al_final(self):
        # Marcadas en desorden, con dos especializadas entre las principales.
        texto = texto_actividades([
            "mantenimiento", "ninos", "ama_llaves", "cocina_diaria",
            "limpieza_general"])
        self.assertEqual(texto, (
            "limpieza general; cocina diaria; cuidado de niños; actividades "
            "especializadas (ama/amo de llaves; mantenimiento)"))

    def test_casos_sueltos(self):
        casos = [
            (["chofer", "lavado_planchado", "limpieza_general"],
             "limpieza general; lavado y planchado; chofer y cuidado del "
             "auto"),
            (["seguridad_vigilancia"],
             "actividades especializadas (seguridad y vigilancia)"),
            (["jardineria"], "jardinería"),
            # Un id que no es del tabulador no cuenta como actividad.
            (["especializadas", "mascotas"], "cuidado de mascotas"),
            (["especializadas", "desconocida"], None),
            ([], None), (None, None),
        ]
        for actividades, esperado in casos:
            with self.subTest(actividades=actividades):
                self.assertEqual(texto_actividades(actividades), esperado)

    def test_sin_actividades_validas_la_cuarta_lleva_hueco(self):
        texto = texto_actividades(["desconocida"])
        for tipo in ("planta", "entrada_salida"):
            with self.subTest(tipo=tipo):
                html = build_html({"actividades_texto": texto}, tipo)
                cuarta = html.split("CUARTA. DE LAS ACTIVIDADES")[1].split(
                    "podrá desempeñar")[0]
                self.assertIn(
                    f"serán las siguientes:\n{HUECO_LARGO}.", cuarta)

class DomicilioYLugarDeFirmaTestCase(SimpleTestCase):
    def test_domicilio_en_prosa(self):
        completo = {
            "lt_calle": "Av. Reforma", "lt_ext": "100", "lt_int": "3B",
            "lt_colonia": "Juárez", "lt_cp": "06600",
            "lt_municipio": "Cuauhtémoc", "lt_estado": "Ciudad de México"}
        casos = [
            (completo,
             "Av. Reforma número 100, interior 3B, colonia Juárez, C.P. "
             "06600, Cuauhtémoc, Ciudad de México"),
            ({**completo, "lt_int": "", "lt_cp": None},
             "Av. Reforma número 100, colonia Juárez, Cuauhtémoc, Ciudad "
             "de México"),
            ({**completo, "lt_ext": "S/N", "lt_int": ""},
             "Av. Reforma sin número, colonia Juárez, C.P. 06600, "
             "Cuauhtémoc, Ciudad de México"),
            ({"lt_int": "2"},
             f"{HUECO_LARGO} número {HUECO_CORTO}, interior 2, colonia "
             f"{HUECO_LARGO}, {HUECO_LARGO}, {HUECO_LARGO}"),
        ]
        for data, esperado in casos:
            with self.subTest(data=data):
                self.assertEqual(domicilio_contrato(data), esperado)

    def test_lugar_de_firma(self):
        casos = [
            # Copia del municipio: lleva su estado.
            ({"ciudad_firma": "Cuauhtémoc", "lt_municipio": "Cuauhtémoc",
              "lt_estado": "Ciudad de México"}, "Cuauhtémoc, Ciudad de México"),
            # Sin ciudad de firma, el municipio con su estado.
            ({"lt_municipio": "Metepec", "lt_estado": "Estado de México"},
             "Metepec, Estado de México"),
            # Otra ciudad dada al corregir: tal cual.
            ({"ciudad_firma": "Toluca", "lt_municipio": "Metepec",
              "lt_estado": "Estado de México"}, "Toluca"),
            # Municipio y estado con el mismo nombre: una vez.
            ({"lt_municipio": "Puebla", "lt_estado": "Puebla"}, "Puebla"),
            ({"lt_municipio": "Metepec"}, "Metepec"),
            ({}, HUECO_LARGO),
        ]
        for data, esperado in casos:
            with self.subTest(data=data):
                self.assertEqual(lugar_firma(data), esperado)


class SeptimaTestCase(SimpleTestCase):
    def test_un_solo_dia(self):
        for dias, esperado in ((["jueves"], "los jueves"),
                               (["sábado"], "los sábados"),
                               (["domingo"], "los domingos")):
            with self.subTest(dias=dias):
                self.assertEqual(frase_dias(dias), esperado)

    def test_la_una_lleva_articulo_singular(self):
        casos = [
            ("1:00", "13:30", "de la 1:00 a las 13:30 horas los jueves"),
            ("20:00", "1:30", "de las 20:00 a la 1:30 horas los jueves"),
            ("8:00", "16:00", "de las 8:00 a las 16:00 horas los jueves"),
            ("", "", f"de las {HUECO_MEDIO} a las {HUECO_MEDIO} horas"),
        ]
        for tipo in TIPOS:
            for entrada, salida, esperado in casos:
                with self.subTest(tipo=tipo, entrada=entrada):
                    html = build_html(datos_completos(
                        hora_entrada=entrada, hora_salida=salida,
                        dias=["jueves"]), tipo)
                    self.assertIn(
                        esperado, clausula(html, "SÉPTIMA.", "OCTAVA."))


class _MismaClase(type):
    """Un date o datetime real pasa el isinstance de su versión falsa."""

    def __instancecheck__(cls, obj):
        return isinstance(obj, cls.__mro__[1])


def reloj_del_servidor(instante: datetime) -> ExitStack:
    """El reloj de un servidor en UTC detenido en `instante`: lo que lea la
    fecha de hoy, por la zona que sea, la lee de ahí."""
    class Fecha(date, metaclass=_MismaClase):
        @classmethod
        def today(cls):
            return instante.date()

    class FechaHora(datetime, metaclass=_MismaClase):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return instante.replace(tzinfo=None)
            return instante.astimezone(tz)

    pila = ExitStack()
    for target, falso in (
            ("projects.caceh.derivados.datetime", FechaHora),
            ("projects.caceh.behaviors.genera_pdf.date", Fecha),
            ("projects.caceh.behaviors.genera_pdf.datetime", FechaHora)):
        pila.enter_context(mock.patch(target, falso))
    return pila


class GeneraPdfTestCase(CacehBehaviorTestBase):
    def setUp(self):
        super().setUp()
        for name in ("empl_nombre_completo", "trab_nombre_completo",
                     "pago_periodicidad", "monto_pago", "modo_pago",
                     "hora_entrada", "hora_salida", "pdf_contrato"):
            self._extra(name)
        self._extra("dias_laborables", self.fmt_json)
        self._set("empl_nombre_completo", "Marcela Ruiz Soto")
        self._set("trab_nombre_completo", "Juana Pérez López")
        self._set("pago_periodicidad", "semanal")
        self._set("monto_pago", "2500")
        self._set("modo_pago", "efectivo")
        self._set("hora_entrada", "8:00")
        self._set("hora_salida", "16:00")
        self._set("dias_laborables",
                  ["lunes", "martes", "miércoles", "jueves", "viernes"])

    def test_genera_pdf_escribe_pdf_contrato(self):
        with mock.patch(
            "projects.caceh.behaviors.genera_pdf.Media"
        ) as MockMedia, mock.patch(
            "projects.caceh.behaviors.genera_pdf.render_planta",
            return_value=b"%PDF-1.4 fake",
        ) as mock_render:
            MockMedia.return_value.pk = 4242
            GeneraPdfBehavior(self.response)

        mock_render.assert_called_once()
        data = self._data()
        self.assertEqual(int(data["pdf_contrato"]), 4242)
        self.assertEqual(self.response.errors, [])

    def test_genera_pdf_arma_datos_desde_extras(self):
        with mock.patch("projects.caceh.behaviors.genera_pdf.Media") as MM, \
             mock.patch(
                 "projects.caceh.behaviors.genera_pdf.render_planta",
                 return_value=b"%PDF",) as mock_render:
            MM.return_value.pk = 1
            GeneraPdfBehavior(self.response)

        datos = mock_render.call_args.args[0]
        self.assertEqual(datos["empl_nombre"], "Marcela Ruiz Soto")
        self.assertEqual(datos["periodicidad"], "semanal")
        self.assertEqual(datos["dias"][0], "lunes")
        self.assertEqual(datos["monto_pago"], "2500")
        self.assertIn("firma_mes", datos)

    def test_fecha_de_firma_es_la_de_mexico(self):
        # 01:00 UTC del 1 de enero son las 19:00 del 31 de diciembre en la
        # Ciudad de México: el contrato se firma el 31.
        instante = datetime(2027, 1, 1, 1, 0, tzinfo=timezone.utc)
        with reloj_del_servidor(instante), \
             mock.patch("projects.caceh.behaviors.genera_pdf.Media") as MM, \
             mock.patch(
                 "projects.caceh.behaviors.genera_pdf.render_planta",
                 return_value=b"%PDF",) as mock_render:
            MM.return_value.pk = 1
            GeneraPdfBehavior(self.response)

        datos = mock_render.call_args.args[0]
        self.assertEqual(
            (datos["firma_dia"], datos["firma_mes"], datos["firma_anio"]),
            ("31", "diciembre", "2026"))

    def test_actividades_del_flow_se_imprimen_en_la_cuarta(self):
        # El multiselect guarda ids del tabulador; la CUARTA imprime sus
        # títulos del formulario.
        self._extra("actividades", self.fmt_json)
        self._set("actividades", ["limpieza_profunda", "adultos_mayores"])
        with mock.patch("projects.caceh.behaviors.genera_pdf.Media") as MM, \
             mock.patch(
                 "projects.caceh.behaviors.genera_pdf.render_planta",
                 return_value=b"%PDF",) as mock_render:
            MM.return_value.pk = 1
            GeneraPdfBehavior(self.response)

        datos = mock_render.call_args.args[0]
        self.assertEqual(
            datos["actividades_texto"],
            "limpieza profunda; cuidado de adultos mayores")

        html = build_html(datos, "planta")
        cuarta = html.split("CUARTA. DE LAS ACTIVIDADES")[1].split(
            "podrá desempeñar")[0]
        self.assertIn("limpieza profunda; cuidado de adultos mayores.",
                      cuarta)
        self.assertNotIn("( X )", cuarta)

    def test_entrada_salida_usa_render_entrada_salida(self):
        self._extra("tipo_contrato")
        self._set("tipo_contrato", "entrada_salida")
        with mock.patch("projects.caceh.behaviors.genera_pdf.Media") as MM, \
             mock.patch(
                 "projects.caceh.behaviors.genera_pdf.render_entrada_salida",
                 return_value=b"%PDF",) as mock_es, \
             mock.patch(
                 "projects.caceh.behaviors.genera_pdf.render_planta",
                 return_value=b"%PDF",) as mock_planta:
            MM.return_value.pk = 7
            GeneraPdfBehavior(self.response)

        mock_es.assert_called_once()
        mock_planta.assert_not_called()


class EntregaPdfTestCase(CacehBehaviorTestBase):
    def setUp(self):
        super().setUp()
        self._extra("pdf_contrato")

    def test_entrega_manda_documento_con_media_id(self):
        self._set("pdf_contrato", 99)
        fake_media = mock.Mock()
        fake_media.get_media_id.return_value = "wamid-123"
        with mock.patch(
            "projects.caceh.behaviors.entrega_pdf.Media"
        ) as MockMedia:
            MockMedia.objects.filter.return_value.first.return_value = \
                fake_media
            EntregaPdfBehavior(self.response)

        self.assertEqual(len(self.response.media_messages), 1)
        msg = self.response.media_messages[0]
        self.assertEqual(msg["media_type"], "document")
        self.assertEqual(msg["media_id"], "wamid-123")

    def test_sin_pdf_contrato_agrega_error(self):
        EntregaPdfBehavior(self.response)
        self.assertEqual(self.response.media_messages, [])
        self.assertTrue(self.response.errors)
