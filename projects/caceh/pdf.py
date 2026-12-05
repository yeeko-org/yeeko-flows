"""Render del contrato a PDF (slice planta).

render_planta(datos) -> bytes: lee el template Jinja2 desde el paquete y lo pasa
por WeasyPrint. Es puro: recibe el dict de datos ya armado (lo construye el
behavior genera_pdf) y devuelve los bytes del PDF; no toca BD ni red.
"""
from decimal import Decimal, InvalidOperation
from pathlib import Path

from jinja2 import Template
from num2words import num2words
from weasyprint import HTML

from projects.caceh.derivados import (
    HUECO_CORTO, HUECO_LARGO, HUECO_MEDIO, domicilio_contrato,
    frase_descanso_planta, frase_dias, frase_periodicidad, hora_con_articulo,
    lugar_firma)

_TEMPLATES_DIR = Path(__file__).parent / "templates" / "caceh"
HUECOS = {"corto": HUECO_CORTO, "medio": HUECO_MEDIO, "largo": HUECO_LARGO}

_TEMPLATES = {
    "planta": "contrato_planta.html",
    "entrada_salida": "contrato_entrada_salida.html",
}


def _apocope(palabras: str) -> str:
    """'uno' se apocopa ante sustantivo y ante «mil»: «veintiún pesos»,
    «ciento un pesos», «veintiún mil pesos», «doscientos un mil». num2words
    da la forma de contar («veintiuno mil»)."""
    tokens = palabras.split()
    for i, token in enumerate(tokens):
        antes_de_sustantivo = i == len(tokens) - 1 or tokens[i + 1] == "mil"
        if antes_de_sustantivo and token.endswith("uno"):
            tokens[i] = ("veintiún" if token == "veintiuno"
                         else token[:-len("uno")] + "un")
    return " ".join(tokens)


def _parse_monto(valor):
    """Decimal positivo o None: la misma noción de «monto usable» para el
    número formateado y su versión en letras."""
    try:
        monto = Decimal(str(valor).replace("$", "").replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None
    return monto if monto > 0 else None


def monto_formateado(valor) -> str:
    """'2,500.00': miles con coma y dos decimales fijos. Vacía si no hay
    monto, para que la plantilla omita también el signo $."""
    monto = _parse_monto(valor)
    return f"{monto:,.2f}" if monto is not None else ""


def monto_en_letras(valor) -> str:
    """Monto en palabras para la QUINTA, en el formato del contrato original:
    'dos mil quinientos pesos 00/100 M.N.'. Cadena vacía si no hay monto
    usable: lo no capturado se omite, nunca se imprime una línea en blanco."""
    monto = _parse_monto(valor)
    if monto is None:
        return ""
    pesos, centavos = divmod(int(monto.scaleb(2).to_integral_value()), 100)
    letras = _apocope(num2words(pesos, lang="es"))
    if pesos == 1:
        unidad = "peso"
    elif letras.endswith(("millón", "millones")):
        unidad = "de pesos"
    else:
        unidad = "pesos"
    return f"{letras} {unidad} {centavos:02d}/100 M.N."


def build_html(datos: dict, tipo_contrato: str = "planta") -> str:
    """Render del HTML del contrato según la modalidad. Separado de WeasyPrint
    para poder afirmar el contenido en tests sin generar el PDF."""
    name = _TEMPLATES.get(tipo_contrato, _TEMPLATES["planta"])
    tpl = (_TEMPLATES_DIR / name).read_text(encoding="utf-8")
    # Las frases se derivan aquí y no en genera_pdf para que valgan igual
    # en cualquier ruta de render (incluidas las pruebas del HTML). La
    # QUINTA imprime el pago tal como se pactó, no su equivalente diario.
    dias = datos.get("dias") or []
    datos = {**datos, "hueco": HUECOS,
             "salario_monto": monto_formateado(datos.get("monto_pago")),
             "salario_letras": monto_en_letras(datos.get("monto_pago")),
             "salario_frase": frase_periodicidad(datos.get("periodicidad")),
             "domicilio_texto": domicilio_contrato(datos),
             "lugar_firma": lugar_firma(datos),
             "entrada_frase": hora_con_articulo(datos.get("hora_entrada")),
             "salida_frase": hora_con_articulo(datos.get("hora_salida")),
             "dias_frase": frase_dias(dias),
             "descanso_planta": frase_descanso_planta(dias)}
    return Template(tpl).render(**datos)


def render_planta(datos: dict) -> bytes:
    return HTML(string=build_html(datos, "planta")).write_pdf()


def render_entrada_salida(datos: dict) -> bytes:
    return HTML(string=build_html(datos, "entrada_salida")).write_pdf()