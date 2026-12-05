"""genera_pdf — arma el PDF del contrato planta y lo deja como Media (pieza E5).

Construye el dict de datos desde los extras del miembro, lo renderiza con
render_planta y crea un Media (que al guardarse se auto-sube a WhatsApp). Escribe
{{pdf_contrato}} con el pk del Media para que entrega_pdf lo recupere.
"""
from datetime import date, datetime

from django.core.files.base import ContentFile

from infrastructure.persistent_media.models import Media
from projects.caceh.behaviors.base import CacehBehaviorBase
from projects.caceh.derivados import (
    MESES, hoy_mexico, texto_actividades, texto_comidas, texto_minutos,
    una_actividad)
from projects.caceh.pdf import render_entrada_salida, render_planta


def _texto_descanso(minutos) -> str:
    """Minutos como texto para la OCTAVA: 30 -> '30 minutos', 60 -> '1 hora',
    90 -> '1 hora y 30 minutos'. Vacío si no hay dato (planta no lo
    captura)."""
    return texto_minutos(minutos)


def _fecha_partes(valor) -> tuple[str, str, str]:
    """(día, mes en palabra, año) de un date o texto 'd/m/Y'. Vacías si no
    hay fecha: la plantilla deja el hueco para escribirla a mano."""
    d = None
    if isinstance(valor, date):
        d = valor
    elif isinstance(valor, str) and valor.strip():
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
            try:
                d = datetime.strptime(valor.strip(), fmt).date()
                break
            except ValueError:
                continue
    if d is None:
        return "", "", ""
    return str(d.day), MESES[d.month], str(d.year)


class GeneraPdfBehavior(CacehBehaviorBase):
    behavior_name = "genera_pdf"

    def run(self) -> None:
        datos = self._build_datos()
        if self._read("tipo_contrato") == "entrada_salida":
            pdf = render_entrada_salida(datos)
        else:
            pdf = render_planta(datos)

        media = Media(
            account=self.account,
            file=ContentFile(pdf, name="contrato.pdf"),
            media_type="document",
        )
        media.save()

        self._write("pdf_contrato", media.pk)

    def _build_datos(self) -> dict:
        hoy_dia, hoy_mes, hoy_anio = _fecha_partes(hoy_mexico())
        if self._read("es_retroactivo") == "si":
            ini_dia, ini_mes, ini_anio = _fecha_partes(
                self._read("fecha_inicio"))
        else:
            ini_dia, ini_mes, ini_anio = hoy_dia, hoy_mes, hoy_anio

        return {
            "empl_nombre": self._read("empl_nombre_completo", ""),
            "trab_nombre": self._read("trab_nombre_completo", ""),
            # Domicilio del lugar de trabajo = domicilio de la empleadora
            # (declaración II.B y TERCERA).
            "lt_calle": self._read("lt_calle", ""),
            "lt_ext": self._read("lt_ext", ""),
            "lt_int": self._read("lt_int", ""),
            "lt_colonia": self._read("lt_colonia", ""),
            "lt_cp": self._read("lt_cp", ""),
            "lt_municipio": self._read("lt_municipio", ""),
            "lt_estado": self._read("lt_estado", ""),
            "inicio_dia": ini_dia,
            "inicio_mes": ini_mes,
            "inicio_anio": ini_anio,
            "actividades_texto": texto_actividades(
                self._read("actividades")),
            "actividades_una": una_actividad(self._read("actividades")),
            # El pago tal como se pactó; el diario es solo para el tabulador.
            "monto_pago": self._read("monto_pago", ""),
            "periodicidad": self._read("pago_periodicidad", ""),
            "modo_pago": self._read("modo_pago", ""),
            "hora_entrada": self._read("hora_entrada", ""),
            "hora_salida": self._read("hora_salida", ""),
            "dias": self._read("dias_laborables") or [],
            # Descanso: solo lo captura entrada por salida (OCTAVA); en planta
            # estos quedan vacíos.
            "descanso_texto": _texto_descanso(
                self._read("descanso_minutos")),
            "comidas_texto": texto_comidas(
                self._read("comidas_incluidas")),
            "ciudad_firma": self._read("ciudad_firma", ""),
            "firma_dia": hoy_dia,
            "firma_mes": hoy_mes,
            "firma_anio": hoy_anio,
        }
