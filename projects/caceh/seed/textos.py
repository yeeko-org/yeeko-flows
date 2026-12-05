"""Textos del seed que comparten varias piezas."""

# Lo que oye la persona cuando una unidad agota sus repreguntas en un dato
# obligatorio: el contrato deja el hueco para escribirlo a mano.
NO_ENTENDI_DATO = (
    "No logré entender ese dato. Sigamos; lo pueden escribir a mano en el "
    "contrato.")

# Con mes y año basta: el esquema Fecha toma el día 1.
PREGUNTA_FECHA = (
    "Por favor, escribe la fecha en que empezó este trabajo. Con el mes y "
    "el año es suficiente. Por ejemplo: marzo de 2020.")

# El WhatsApp de CACEH que atienden personas. El enlace abre el chat directo,
# sin guardar el contacto; wa.me lo pide con lada de país y sin espacios.
CACEH_PHONE = "55 1066 2703"
CACEH_CHAT_URL = "https://wa.me/52" + CACEH_PHONE.replace(" ", "")
