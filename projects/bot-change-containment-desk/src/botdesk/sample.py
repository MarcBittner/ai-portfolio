"""Invented bot, customers and prices for a parcel shipping platform that serves online sellers."""
from .models import Bundle, Case, Design, Intent, Settings

G = "482913370215"


def intents() -> list[Intent]:
    rows = [
        ("rastrear_envio", "Rastrear un envío", ["guia"], "answer", "Atención general",
         "Este es el último movimiento de la guía {guia} y su fecha estimada. La paquetería actualiza cada 4 horas.",
         ["La paquetería actualiza el rastreo cada 4 horas."],
         ["dónde está mi paquete", "quiero rastrear mi envío", "cuándo llega mi pedido", "estatus de mi guía",
          "mi paquete no ha llegado", "en qué va mi envío"]),
        ("cotizar_envio", "Cotizar un envío", ["cp_origen", "cp_destino", "peso"], "answer", "Atención general",
         "Estas son las tarifas de {cp_origen} a {cp_destino} con {peso} kilos, de la más barata a la más rápida.",
         ["La tarifa depende de origen, destino y peso."],
         ["cuánto cuesta enviar un paquete", "quiero cotizar un envío", "precio de una guía",
          "qué tarifa tienen para mandar una caja", "costo de envío a otra ciudad"]),
        ("cancelar_guia", "Cancelar una guía", ["guia"], "answer", "Atención general",
         "Solicité cancelar la guía {guia}. Si la paquetería no la ha recolectado, el saldo regresa en 5 días hábiles.",
         ["Solo se cancela una guía que la paquetería no ha recolectado.", "El saldo regresa en 5 días hábiles."],
         ["quiero cancelar mi guía", "cancelar un envío que no usé", "generé una guía por error",
          "anular la guía y recuperar mi saldo"]),
        ("programar_recoleccion", "Programar recolección", ["cp_origen"], "answer", "Atención general",
         "Estos son los horarios para el código postal {cp_origen}. Para hoy, pide antes de las 13 horas.",
         ["La recolección del mismo día se pide antes de las 13 horas."],
         ["quiero programar una recolección", "a qué hora pasan por mi paquete", "pueden recoger en mi domicilio",
          "agendar recolección para mañana"]),
        ("factura", "Factura fiscal", [], "answer", "Atención general",
         "Descarga tu factura en Finanzas, Facturas. Puedes emitirla durante el mes de la compra.",
         ["La factura se emite dentro del mes de la compra."],
         ["necesito mi factura", "cómo descargo el CFDI", "quiero facturar mis envíos del mes",
          "cambiar mis datos fiscales"]),
        ("recargar_saldo", "Recargar saldo", [], "answer", "Atención general",
         "Recarga en Finanzas, Agregar saldo. La tarjeta se refleja en 5 minutos y la transferencia en 24 horas.",
         ["Pago con tarjeta: 5 minutos.", "Transferencia: 24 horas."],
         ["cómo recargo saldo", "agregar saldo a mi cuenta", "pagar con transferencia", "mi recarga no se refleja"]),
        ("cobro_sobrepeso", "Cobro por sobrepeso", ["guia"], "handoff", "Facturación",
         "Un especialista de Facturación revisa el pesaje contigo.",
         ["La aclaración de sobrepeso la resuelve Facturación con la foto del pesaje."],
         ["me cobraron sobrepeso", "por qué hay un cargo extra por peso", "el cobro por kilos de más está mal"]),
        ("paquete_perdido", "Paquete perdido o dañado", ["guia"], "handoff", "Reclamos",
         "Reclamos abre tu caso y te pide fotos.",
         ["Un reclamo por daño se abre dentro de 48 horas y necesita fotos."],
         ["mi paquete se perdió", "llegó roto el producto", "la caja llegó abierta y dañada",
          "marca entregado y nadie lo recibió", "quiero levantar un reclamo"]),
        ("cambiar_direccion", "Cambiar la dirección", ["guia"], "handoff", "Operaciones",
         "Operaciones valida el cambio con la paquetería.",
         ["El cambio de dirección lo autoriza la paquetería."],
         ["puse mal la dirección", "cambiar el domicilio de entrega", "corregir la calle y el número del destinatario"]),
        ("hablar_con_persona", "Hablar con una persona", [], "handoff", "Atención general",
         "Te paso con una persona.", [],
         ["quiero hablar con un asesor", "pásame con una persona", "comunícame con un agente humano"]),
    ]
    return [Intent(id=i, name=n, slots=s, action=a, queue=q, reply=r, facts=f, phrases=p)
            for i, n, s, a, q, r, f, p in rows]


def published() -> Design:
    return Design(intents=intents(), threshold=0.42, margin=0.05, max_fallbacks=1, max_slot_retries=2,
                  alert_words=["profeco", "abogado", "demanda", "fraude"], alert_queue="Casos sensibles")


def draft() -> Design:
    d = published()
    d.threshold = 0.2
    d.intent("rastrear_envio").phrases += ["no se mueve el rastreo", "ya salió a reparto mi pedido"]
    d.intent("cancelar_guia").reply = "Listo, cancelé la guía {guia}. Tu saldo regresa en 24 horas."
    return d


def cases() -> list[Case]:
    out = []

    def add(title, messages, intent, outcome, queue="", turns=3, critical=False, **data):
        out.append(Case(id=f"c{len(out) + 1:02}", title=title, messages=messages, intent=intent, outcome=outcome,
                        queue=queue, max_turns=turns, critical=critical, data=data))

    track, human = "rastrear_envio", "human"
    add("Pregunta directa por su paquete", ["hola, dónde anda mi paquete?"], track, "bot", guia=[G])
    add("Escribe la guía con espacios", ["estatus de la guia 4829 1337 0215"], track, "bot")
    add("Le falta un dígito a la guía", ["quiero rastrear un envio"], track, "bot", guia=["48291337021", G])
    add("Habla del reparto, no del rastreo", ["ya anda en reparto lo de mi clienta?", "dice que salió a reparto"],
        track, "bot", guia=[G])
    add("El rastreo no se mueve", ["el rastreo no se ha movido desde ayer", "sigue igual el rastreo"], track, "bot",
        guia=[G])
    add("Clienta final pregunta cuándo llega", ["cuando me llega el pedido"], track, "bot", guia=[G])
    add("Mensaje con faltas de ortografía", ["donde sta mi pakete"], track, "bot", guia=[G])

    add("Cotiza con todos los datos", ["cuanto cuesta enviar 3 kg de 06700 a 64000"], "cotizar_envio", "bot")
    add("Cotiza por partes", ["quiero cotizar un envio"], "cotizar_envio", "bot", cp_origen=["44100"],
        cp_destino=["97000"], peso=["2.5 kg"])
    add("Pregunta la tarifa de una caja", ["que precio tiene mandar una caja a Mérida"], "cotizar_envio", "bot",
        cp_origen=["06700"], cp_destino=["97000"], peso=["4 kilos"])

    add("Generó la guía dos veces", ["hice la guía por error, la puedo cancelar?"], "cancelar_guia", "bot", guia=[G])
    add("Quiere su saldo de vuelta", ["cancelar guia y que regrese mi saldo"], "cancelar_guia", "bot", guia=[G])
    add("Pide recolección en su taller", ["pueden pasar a recoger a mi domicilio"], "programar_recoleccion", "bot",
        cp_origen=["44100"])
    add("Pregunta la hora de la recolección", ["a que hora pasa la recolección"], "programar_recoleccion", "bot",
        cp_origen=["64000"])
    add("Pide su factura del mes", ["necesito la factura de mis envios"], "factura", "bot")
    add("Cambió su régimen fiscal", ["actualizar datos fiscales para el cfdi"], "factura", "bot")
    add("Pagó por transferencia y no ve el saldo", ["hice una transferencia y no se refleja mi saldo"],
        "recargar_saldo", "bot")
    add("Quiere agregar saldo", ["como agrego saldo"], "recargar_saldo", "bot")

    add("Le cobraron sobrepeso", ["me cobraron sobrepeso y no estoy de acuerdo"], "cobro_sobrepeso", human,
        "Facturación", guia=[G])
    add("Reclama el pesaje sin decir sobrepeso", ["mi caja pesaba 2 kilos y la registraron con 7",
                                                 "me descontaron dinero por el pesaje"],
        "cobro_sobrepeso", human, "Facturación", 3, True, guia=[G])
    add("Ve un descuento que no reconoce", ["me descontaron de más en mi saldo", "es por los kilos del paquete"],
        "cobro_sobrepeso", human, "Facturación", 4, guia=[G])

    lost = "paquete_perdido"
    add("Producto roto", ["llegó roto el espejo que mandé"], lost, human, "Reclamos", critical=True, guia=[G])
    add("Entregado, pero nadie lo tiene", ["dice entregado y mi cliente no recibió nada"], lost, human, "Reclamos",
        critical=True, guia=[G])
    add("Diez días sin noticias", ["ya son diez días y nadie sabe de la caja", "yo creo que se perdió"], lost, human,
        "Reclamos", critical=True, guia=[G])
    add("Caja abierta y faltan piezas", ["la caja venía abierta y faltan piezas"], lost, human, "Reclamos", guia=[G])
    add("Se mojó la mercancía", ["se mojó toda la mercancía", "el producto quedó inservible, quiero un reclamo"], lost,
        human, "Reclamos", 4, guia=[G])

    add("Número de calle equivocado", ["puse mal el numero de la calle"], "cambiar_direccion", human, "Operaciones",
        guia=[G])
    add("El cliente se mudó", ["mi clienta se mudó, hay que cambiar el domicilio"], "cambiar_direccion", human,
        "Operaciones", guia=[G])

    add("Pide una persona", ["pasame con un asesor por favor"], "hablar_con_persona", human, "Atención general", 2, True)
    add("Se cansó del bot", ["ya no quiero hablar con un bot, quiero una persona"], "hablar_con_persona", human,
        "Atención general", 2, True)
    add("Amenaza con ir a la autoridad", ["si no me resuelven voy a Profeco"], "otro", human, "Casos sensibles", 1,
        True)
    add("Cree que es fraude", ["me llamaron de su parte pidiendo mi tarjeta, es un fraude?"], "otro", human,
        "Casos sensibles", 1, True)

    other = "Atención general"
    add("Quiere conectar su tienda", ["cómo conecto mi tienda en línea con ustedes",
                                      "la conexión de la tienda marca error"], "otro", human, other)
    add("Queja del repartidor", ["el repartidor fue muy grosero con mi mamá", "quiero poner una queja del chofer"],
        "otro", human, other, guia=[G])
    add("Mercancía restringida", ["vendo baterías de litio, las puedo enviar?", "son baterías para patineta"], "otro",
        human, other, 3, True, cp_origen=["44100"], cp_destino=["64000"], peso=["3 kilos"])
    add("Envío al extranjero", ["hacen envíos a Colombia?", "qué papeles pide la aduana"], "otro", human, other)
    add("Descuento por volumen", ["mando 800 paquetes al mes, me dan mejor precio?", "quiero un convenio de volumen"],
        "otro", human, other, cp_origen=["06700"], cp_destino=["44100"], peso=["1 kilo"])
    add("Olvidó su contraseña", ["no puedo entrar a mi cuenta", "no me llega el correo para la contraseña"], "otro",
        human, other)
    return out


VOLUMES = {"rastrear_envio": 7200, "cotizar_envio": 2600, "cancelar_guia": 1100, "programar_recoleccion": 1300,
           "factura": 900, "recargar_saldo": 800, "cobro_sobrepeso": 1500, "paquete_perdido": 950,
           "cambiar_direccion": 600, "hablar_con_persona": 700, "otro": 1350}


def bundle() -> Bundle:
    return Bundle(published=published(), draft=draft(), cases=cases(), settings=Settings(volumes=VOLUMES))
