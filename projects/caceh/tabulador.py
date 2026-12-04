"""Tabulador de salarios CACEH 2026: 10 actividades principales y 6
especializadas, en 6 niveles.

Fuente de diseño: `bot_caceh/tabulador.md`. Única fuente para el seed (las
dos listas del multiselect), para el behavior `calcula_tabulador` y para la
CUARTA del PDF: el salario sugerido es el MÁXIMO de las actividades marcadas
y el aviso se dispara si el pago diario pactado queda debajo del mayor entre
el sugerido menos el margen y el salario mínimo.
"""

MARGEN_MXN = 100
# Salario mínimo diario que citan los contratos de CACEH (= el nivel más
# bajo): el aviso salta debajo de él aunque el margen dé un umbral menor.
SALARIO_MINIMO = 342.47

# Salario del nivel -> name del Media (imagen con salario + IMSS/INFONAVIT)
# y archivo esperado en projects/caceh/assets/tablas/<name>.png.
IMAGENES = {
    342.47: "tabulador_342",
    450.00: "tabulador_450",
    500.00: "tabulador_500",
    600.00: "tabulador_600",
    800.00: "tabulador_800",
    904.00: "tabulador_904",
}

# (id, título ≤30 chars ─ límite de CheckboxGroup ─, description ≤300
# chars o None, salario diario del nivel). Una sesión en curso puede traer
# en sus extras ids de un catálogo anterior (labor_N): ninguno de estos
# debe coincidir con ellos, para que se ignoren y no cuenten como otra
# actividad.
# Tres salarios son provisionales: CACEH no dio monto para alta cocina,
# cuidado de casa o fincas ni mantenimiento; llevan el nivel más alto
# hasta que conteste.
PRINCIPALES = [
    ("limpieza_general", "Limpieza general",
     "Barrer, trapear, sacudir y aspirar", 342.47),
    ("lavado_planchado", "Lavado y planchado", None, 450.00),
    ("limpieza_profunda", "Limpieza profunda",
     "Ventanas, paredes, alfombras, clósets, refri por dentro y detrás de "
     "los muebles", 500.00),
    ("jardineria", "Jardinería", None, 500.00),
    ("mascotas", "Cuidado de mascotas",
     "Comida, medicinas y limpieza de su lugar", 500.00),
    ("cocina_diaria", "Cocina diaria",
     "Incluye planear la comida y hacer las compras", 600.00),
    ("alta_cocina", "Alta cocina",
     "Platillos elaborados de nivel chef, no la comida diaria",
     904.00),  # provisional
    ("chofer", "Chofer y cuidado del auto", None, 800.00),
    ("ninos", "Cuidado de niños",
     "Atenderlos, darles de comer y cuidar que estén seguros", 800.00),
    ("adultos_mayores", "Cuidado de adultos mayores",
     "Acompañar, ayudar en lo diario y dar medicinas", 904.00),
]

# La opción 11 no es una actividad: solo abre la lista de especializadas en
# la misma pantalla. No tiene salario y nunca se guarda en {{actividades}}.
PUERTA_ESPECIALIZADAS = (
    "especializadas", "Actividades especializadas",
    "Ama o amo de llaves, contratar personal, organizar eventos, seguridad "
    "y vigilancia, cuidar una casa o finca, y arreglos de mantenimiento. "
    "Si la marcas te mostraré una nueva lista para que elijas las que se "
    "realizan.")

ESPECIALIZADAS = [
    ("ama_llaves", "Ama/amo de llaves",
     "Organizar la casa y dirigir a quienes trabajan en ella", 800.00),
    ("contratar_personal", "Contratar personal",
     "Buscar, contratar, capacitar y evaluar a quienes trabajan en la casa",
     904.00),
    ("eventos_invitados", "Eventos e invitados",
     "Organizar comidas y fiestas, atender invitados y tener surtida la "
     "casa", 904.00),
    ("seguridad_vigilancia", "Seguridad y vigilancia",
     "Vigilar la casa, controlar quién entra y quién sale, y cuidar las "
     "pertenencias de la familia", 904.00),
    ("casa_fincas", "Cuidado de casa o fincas",
     "Quedarse a cargo de una casa o rancho cuando la familia no está",
     904.00),  # provisional
    ("mantenimiento", "Mantenimiento",
     "Arreglos de la casa: plomería, luz, pintura", 904.00),  # provisional
]

SALARIOS = {item_id: salario
            for item_id, _, _, salario in PRINCIPALES + ESPECIALIZADAS}
TITULOS = {item_id: titulo
           for item_id, titulo, _, _ in PRINCIPALES + ESPECIALIZADAS}
IDS_ESPECIALIZADAS = {item_id for item_id, _, _, _ in ESPECIALIZADAS}


def _opcion(item_id: str, titulo: str, descripcion) -> dict:
    # Sin description la opción sale sin la línea de abajo en el Flow.
    opcion = {"id": item_id, "title": titulo}
    if descripcion:
        opcion["description"] = descripcion
    return opcion


def opciones() -> list[dict]:
    """La lista principal del multiselect de D1, con la puerta al final."""
    return [_opcion(i, t, d) for i, t, d, _ in PRINCIPALES] + [
        _opcion(*PUERTA_ESPECIALIZADAS)]


def opciones_especializadas() -> list[dict]:
    """La lista que aparece al marcar la puerta."""
    return [_opcion(i, t, d) for i, t, d, _ in ESPECIALIZADAS]
