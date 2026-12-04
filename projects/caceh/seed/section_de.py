"""§D · Actividades y tabulador + §E · Cierre v1: PDF y registro."""
from infrastructure.box.models import Piece

from projects.caceh import tabulador
from services.seeder import FlowSeeder

# Flow de lista dependiente (multiselect_dependent_list.flow.json),
# publicado en la WABA de CACEH (1628687012322287): los Flows
# son por WABA, así que un número de otra cuenta no lo abre.
FLOW_ID_DESC = "1506628934898864"


def wire(sdr: FlowSeeder, p: dict[str, Piece]) -> None:
    # D1 ☑️ las 10 actividades principales más la puerta a las 6
    # especializadas, que aparecen en la misma pantalla al marcarla; el
    # submit escribe las dos listas juntas, sin la puerta, en
    # {{actividades}} y avanza directo a D4 (la regla es max en
    # calcula_tabulador).
    sdr.wa_form_step(
        p["d_actividades"], p["d_check_tabulador"],
        flow_id=FLOW_ID_DESC,
        body="¿Cuáles actividades realiza la persona trabajadora? 🧹",
        extra="actividades", min=1,
        options=tabulador.opciones(),
        label="¿Cuáles actividades realiza?",
        hint="(Puedes señalar varias)",
        dependent_options=tabulador.opciones_especializadas(),
        dependent_label="¿Cuáles de estas realiza?",
        dependent_hint="(Debes señalar al menos una)",
        gateway_option=tabulador.PUERTA_ESPECIALIZADAS[0])

    # D4: el tabulador nace ENCENDIDO; "no" es el apagador de config.
    sdr.bifurcation(
        p["d_check_tabulador"], "tabulador_activo",
        [("no", p["e_resumen"])],
        default_dest=p["d_calcula_tabulador"])

    # D5 -> D6: el behavior escribe {{salario_sugerido}} y {{salario_bajo}}
    # (y manda la imagen del nivel si está bajo); D6 solo enruta.
    sdr.behavior_step(p["d_calcula_tabulador"], "calcula_tabulador",
                      p["d_checa_salario"])
    sdr.bifurcation(
        p["d_checa_salario"], "salario_bajo",
        [("si", p["d_sugerencia"])],
        default_dest=p["e_resumen"])

    sdr.buttons(p["d_sugerencia"], (
        "El pago que me contaste queda abajo del tabulador de CACEH para "
        "esas actividades: lo sugerido es ${{salario_sugerido}} al día "
        "(arriba te mandé la tabla). 📊\n\n"
        "¿Quieres que una asesora de CACEH te contacte para definir un "
        "sueldo más justo?"), [
        ("Sí, contactar", p["d_contacto"],
         {"enviar_contacto_caceh": "si"}),
        ("Dejarlo así", p["e_resumen"], None),
    ])

    sdr.msg(p["d_contacto"], (
        "Va. 💚 En los próximos días alguien de CACEH te va a escribir "
        "para ayudarles a definir un salario más justo. Sigamos con el "
        "contrato."))
    sdr.link(p["d_contacto"], p["e_resumen"])

    # §E en orden: E5 arma el PDF y deja {{pdf_contrato}}; E6 lo lee para
    # ligar el Media a la constancia y fija flujo_completado; E7 lo envía.
    sdr.behavior_step(p["e_genera_pdf"], "genera_pdf", p["e_registra"])
    sdr.behavior_step(p["e_registra"], "registra_contrato",
                      p["e_entrega_pdf"])
    sdr.behavior_step(p["e_entrega_pdf"], "entrega_pdf",
                      p["e_seguro_social"])

    # Pieza aparte y antes de la despedida: así la despedida es la última
    # salida con fragmento y un «Hola» posterior repite solo ella, con su
    # botón al final de la pantalla (default_text).
    sdr.msg(p["e_seguro_social"], (
        "Y recuerda: todas las personas trabajadoras del hogar tienen "
        "derecho a la seguridad social. 🏥\n\n"
        "La Ley del Seguro Social dice que la persona empleadora es quien "
        "debe hacer el registro en el IMSS. Aquí se hace: "
        "https://www.imss.gob.mx/personas-trabajadoras-hogar\n\n"
        "El seguro social del IMSS incluye consultas, medicinas, pago "
        "durante una incapacidad, guardería y ahorro para la pensión y la "
        "vivienda. También cubre a la familia de la persona trabajadora."))
    sdr.embedded(p["e_seguro_social"], p["e_despedida"])

    # La fecha y el descanso salen solo cuando aplican: sus derivados se
    # borran si no, y el motor omite el renglón con sus variables vacías.
    sdr.buttons(p["e_resumen"], (
        "Esto es lo que tengo. Échale un último ojo 👀\n"
        "👥 {{trab_nombre_completo}} y {{empl_nombre_completo}}\n"
        "📄 Contrato {{modalidad_texto}}\n"
        "📅 El trabajo empezó el {{fecha_inicio_texto}}\n"
        "🗓️ {{jornada_texto}}\n"
        "☕ Descanso de {{descanso_texto}}\n"
        "🏠 {{lt_texto}}\n"
        "💵 ${{monto_texto}} {{frase_periodicidad}}, pago en {{modo_pago}}\n"
        "🖊️ Se firma en {{ciudad_firma}}, con fecha de hoy"), [
        ("Todo correcto", p["e_genera_pdf"], None),
        ("Corregir algo", p["e_corrige"], None),
    ])

    # E4 corrección por IA (task-27): texto libre -> corrige_por_ia escribe
    # los extras corregidos -> se recalcula el diario y el veredicto del
    # tabulador (sin aviso) -> el resumen se re-pinta. Si la persona quiere
    # cambiar actividades se reabre el Flow de D1, cuya cadena ya desemboca
    # en el resumen.
    sdr.capture(
        p["e_corrige"],
        "Dime qué está mal y cómo debe quedar. Escríbelo con tus palabras. "
        "Puedes incluir todas las correcciones en un solo mensaje: nombres, "
        "montos, actividades, horarios, lugar de trabajo, etc.",
        "respuesta_correccion", p["e_ia_corrige"])
    sdr.behavior_step(
        p["e_ia_corrige"], "corrige_por_ia", p["e_checa_correccion"])
    sdr.bifurcation(
        p["e_checa_correccion"], "ia_completed",
        [("no", p["e_repregunta_correccion"])],
        default_dest=p["e_recalcula"])
    sdr.capture(
        p["e_repregunta_correccion"], "{{ia_pregunta}}",
        "respuesta_correccion", p["e_ia_corrige"])
    # El diario se recalcula siempre (también antes de reabrir actividades,
    # por si en el mismo texto cambió el pago); el tabulador, solo en la
    # ruta de texto: la de actividades ya lo recorre con D4-D6.
    sdr.behavior_step(
        p["e_recalcula"], "calcula_salario_diario",
        p["e_bifurca_correccion"])
    sdr.bifurcation(
        p["e_bifurca_correccion"], "correccion_destino",
        [("actividades", p["d_actividades"])],
        default_dest=p["e_recalcula_tabulador"])
    sdr.behavior_step(
        p["e_recalcula_tabulador"], "calcula_tabulador", p["e_resumen"],
        params={"silencioso": "si"})

    sdr.buttons(p["e_despedida"], (
        "Imprímanlo dos veces y fírmenlo: quien emplea, la persona "
        "trabajadora y un testigo. Guarda bien tu copia: es tu "
        "comprobante. 💚\n\n"
        "Si necesitas otro contrato, con otra persona, aquí sigo."), [
        ("Crear otro contrato", p["e_reinicia"], None),
    ])

    # E10: el behavior borra los datos del contrato anterior y el embedded
    # rinde el saludo, así que la persona reaparece en A1 desde cero
    # (adr-0013: una sesión, un contrato; nada se acumula).
    sdr.behavior_step(p["e_reinicia"], "reinicia_contrato", p["a_saludo"])
