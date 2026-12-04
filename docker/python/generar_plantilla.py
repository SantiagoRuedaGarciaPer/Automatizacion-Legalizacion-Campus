import base64
from pydantic import BaseModel
from pypdf import PdfReader, PdfWriter
from PIL import Image

from io import BytesIO
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import load_workbook
import json
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
from num2words import num2words
from decimal import Decimal, ROUND_HALF_UP
from xml.sax.saxutils import escape

import os
import mysql.connector
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

app = FastAPI()


ENCABEZADO = {
    "linea_negocio": "H4",
    "zona": "AC4",
    "solicitante": "F5",
    "centro_costos": "Z5",
    "no_anticipo": "AI5",
    "cedula": "G6",
    "fecha_inicio": "T6",
    "fecha_final": "AD6",
    "fecha_solicitud": "G7",
    "ciudad_origen": "T7",
    "ciudad_destino": "AD7",
    "actividad": "G8",
    "funcionario_consignar": "I9",
    "entidad_bancaria": "AA9",
    "tipo_cuenta": "I10",
    "numero_cuenta_banco": "AA10",
    "dinero_entregado": "I11",
    "correo": "R12",
    "observaciones": "B14",
}

CAMPOS_FECHA = {"fecha_inicio", "fecha_final", "fecha_solicitud"}
CAMPOS_NUMERO = {"dinero_entregado"}


CONFIGURACIONES = {
    "Gestion Comercial": {
        "hoja": "LEGALIZACION ",
        "fila_inicio": 17,
        "fila_fin": 43,
        "columnas": {
            "fecha": "C",
            "identificacion_emisor": "E",
            "provider": "I",
            "concept": "O",
            "numero": "S",
            "observaciones": "V",
            "total_valor": "AJ",
        },
        "encabezado": ENCABEZADO,
    },

    "Viaticos": {
        "hoja": "LEGALIZACION ",
        "fila_inicio": 17,
        "fila_fin": 43,
        "columnas": {
            "fecha": "C",
            "identificacion_emisor": "E",
            "provider": "I",
            "concept": "O",
            "numero": "S",
            "observaciones": "V",
            "total_valor": "AJ",
        },
        "encabezado": ENCABEZADO,
    },

    "Relaciones Publicas": {
        "hoja": "LEGALIZACION ",
        "fila_inicio": 17,
        "fila_fin": 43,
        "columnas": {
            "fecha": "C",
            "identificacion_emisor": "E",
            "provider": "I",
            "concept": "O",
            "numero": "S",
            "observaciones": "V",
            "total_valor": "AJ",
        },
        "encabezado": ENCABEZADO,
    },
}


def convertir_fecha(valor):
    if not valor:
        return None

    if isinstance(valor, (date, datetime)):
        return valor

    return datetime.strptime(str(valor)[:10], "%Y-%m-%d").date()


def convertir_valor_entero(valor):
    if valor is None or valor == "":
        return None

    numero = Decimal(str(valor).replace(",", "").replace("$", "").strip())

    return int(
        numero.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )


def llenar_encabezado(ws, celdas, datos):
    for campo, valor in datos.items():

        if campo not in celdas:
            raise ValueError(
                f"Campo de encabezado desconocido: '{campo}'. "
                f"Válidos: {list(celdas)}"
            )

        if valor is None or valor == "":
            continue

        if campo in CAMPOS_FECHA:
            valor = convertir_fecha(valor)

        elif campo in CAMPOS_NUMERO:
            valor = float(
                str(valor).replace(",", "").replace("$", "").strip()
            )

        ws[celdas[campo]] = valor


def llenar_gasto(ws, fila, gasto, columnas):

    # Aceptar tanto los nombres del modelo como los de MySQL
    concepto = gasto.get("concepto") or gasto.get("concept") or ""

    nit = (
        gasto.get("identificacion_emisor")
        or gasto.get("nit")
        or ""
    )

    numero_cuenta = (
        gasto.get("numero_cuenta")
        or gasto.get("cuenta_contable")
        or ""
    )

    # Observaciones: concepto relacionado con la cuenta contable
    if numero_cuenta:
        observaciones = (
            f"{concepto} - Cuenta contable: {numero_cuenta}"
        )
    else:
        observaciones = concepto

    # Preparar los datos para Excel
    valores = {
        "fecha": gasto.get("fecha"),
        "identificacion_emisor": str(nit) if nit else "",
        "provider": gasto.get("provider", ""),
        "concept": concepto,
        "numero": gasto.get("numero") or gasto.get("number", ""),
        "observaciones": observaciones,
        "total_valor": convertir_valor_entero(
            gasto.get("total_valor")
            if gasto.get("total_valor") is not None
            else gasto.get("total_value")
        ),
    }

    for campo, columna in columnas.items():

        valor = valores.get(campo)

        if valor is None or valor == "":
            continue

        if campo == "fecha":
            valor = convertir_fecha(valor)

        ws[f"{columna}{fila}"] = valor

        # Mostrar el valor sin decimales
        if campo == "total_valor":
            ws[f"{columna}{fila}"].number_format = '#,##0'

class ArchivoSoporte(BaseModel):
    nombre: str
    mimeType: str
    contenido: str
    soporte_id: int | None = None
    legalizacion_id: int | None = None


class SolicitudSoportes(BaseModel):
    archivos: list[ArchivoSoporte]


@app.post("/generar")
async def generar(
    archivo: UploadFile = File(...),
    plantilla: str = Form(...),
    gastos: str = Form(...),
    encabezado: str = Form("{}"),
):

    config = CONFIGURACIONES.get(plantilla)

    if not config:
        raise HTTPException(
            status_code=400,
            detail=f"Plantilla no configurada: {plantilla}",
        )

    try:
        datos_gastos = json.loads(gastos)
        datos_encabezado = json.loads(encabezado or "{}")

        if not isinstance(datos_gastos, list):
            raise ValueError("El campo gastos debe contener una lista.")

        contenido = await archivo.read()

        wb = load_workbook(
            BytesIO(contenido),
            data_only=False,
        )

        nombre_hoja = config["hoja"]

        if nombre_hoja not in wb.sheetnames:
            raise ValueError(
                f"No existe la hoja '{nombre_hoja}'. "
                f"Hojas disponibles: {wb.sheetnames}"
            )

        ws = wb[nombre_hoja]

        fila_inicio = config["fila_inicio"]
        fila_fin = config["fila_fin"]
        columnas = config["columnas"]

        capacidad = fila_fin - fila_inicio + 1

        if len(datos_gastos) > capacidad:
            raise ValueError(
                f"La plantilla admite {capacidad} gastos; "
                f"se recibieron {len(datos_gastos)}."
            )

        # Llenar encabezado
        llenar_encabezado(
            ws,
            config["encabezado"],
            datos_encabezado,
        )

        # Llenar cada gasto
        for indice, gasto in enumerate(datos_gastos):

            fila = fila_inicio + indice

            llenar_gasto(
                ws,
                fila,
                gasto,
                columnas,
            )

        salida = BytesIO()

        wb.save(salida)
        salida.seek(0)

        nombre_salida = plantilla.replace(" ", "_") + ".xlsx"

        return StreamingResponse(
            salida,
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            headers={
                "Content-Disposition":
                    f'attachment; filename="{nombre_salida}"'
            },
        )

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


@app.post("/unir-soportes")
async def unir_soportes(solicitud: SolicitudSoportes):

    try:
        if not solicitud.archivos:
            raise ValueError("No se recibieron soportes.")

        writer = PdfWriter()

        for archivo in solicitud.archivos:

            contenido = base64.b64decode(
                archivo.contenido,
                validate=True
            )

            # Si el archivo es PDF, agregar todas sus páginas
            if archivo.mimeType == "application/pdf" or contenido.startswith(b"%PDF"):

                pdf = PdfReader(BytesIO(contenido))

                for pagina in pdf.pages:
                    writer.add_page(pagina)

            # Si es una imagen, convertirla a PDF
            elif archivo.mimeType in (
                "image/jpeg",
                "image/jpg",
                "image/png"
            ):

                imagen = Image.open(BytesIO(contenido))

                imagen = imagen.convert("RGB")

                pdf_imagen = BytesIO()

                imagen.save(
                    pdf_imagen,
                    format="PDF",
                    resolution=150.0
                )

                pdf_imagen.seek(0)

                pdf = PdfReader(pdf_imagen)

                for pagina in pdf.pages:
                    writer.add_page(pagina)

            else:
                raise ValueError(
                    f"Formato no soportado: {archivo.nombre}"
                )

        salida = BytesIO()

        writer.write(salida)
        salida.seek(0)

        return StreamingResponse(
            salida,
            media_type="application/pdf",
            headers={
                "Content-Disposition":
                    'attachment; filename="Soportes.pdf"'
            }
        )

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


def fecha_espanol(valor):
    fecha = convertir_fecha(valor)

    meses = [
        "enero", "febrero", "marzo", "abril",
        "mayo", "junio", "julio", "agosto",
        "septiembre", "octubre", "noviembre", "diciembre"
    ]

    return (
        f"{fecha.day} de {meses[fecha.month - 1]} "
        f"de {fecha.year}"
    )


def dinero_letras(valor):
    valor = Decimal(str(valor)).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP
    )

    entero = int(valor)

    letras = num2words(entero, lang="es").upper()

    return f"{letras} PESOS M/CTE"


def obtener_soportes(legalizacion_id):
    conexion = mysql.connector.connect(
        host=os.getenv("DB_HOST", "mysql"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD"),
        database="legalizaciones"
    )
    try:
        cursor = conexion.cursor()
        cursor.execute(
            "SELECT contenido FROM soportes WHERE legalizacion_id = %s",
            (legalizacion_id,)
        )
        return [bytes(fila[0]) for fila in cursor.fetchall()]
    finally:
        conexion.close()


def imagen_a_pdf(contenido):
    imagen = Image.open(BytesIO(contenido))
    imagen = ImageOps.exif_transpose(imagen).convert("RGB")  # endereza fotos de celular

    salida = BytesIO()
    ancho, alto = letter
    margen = 2 * cm

    pagina = canvas.Canvas(salida, pagesize=letter)
    pagina.drawImage(
        ImageReader(imagen),
        margen, margen,
        width=ancho - 2 * margen,
        height=alto - 2 * margen,
        preserveAspectRatio=True,
        anchor="c"
    )
    pagina.save()
    return salida.getvalue()


def crear_marca(texto, ancho, alto):
    salida = BytesIO()
    marca = canvas.Canvas(salida, pagesize=(ancho, alto))
    marca.setFont("Helvetica-Bold", 11)
    marca.drawString(1 * cm, alto - 1 * cm, texto)
    marca.save()
    salida.seek(0)
    return PdfReader(salida).pages[0]


def unir_soportes(cuenta_pdf, datos):
    escritor = PdfWriter()
    escritor.append(PdfReader(cuenta_pdf))

    for indice, gasto in enumerate(datos, start=1):
        soportes = obtener_soportes(gasto["id"])

        if not soportes:
            raise ValueError(f"El gasto '{gasto['concepto']}' no tiene soporte.")

        for contenido in soportes:
            if not contenido.startswith(b"%PDF"):
                contenido = imagen_a_pdf(contenido)

            for original in PdfReader(BytesIO(contenido)).pages:
                pagina = escritor.add_page(original)
                pagina.transfer_rotation_to_content()
                pagina.merge_page(crear_marca(
                    f"ID soporte: {indice}",
                    float(pagina.mediabox.width),
                    float(pagina.mediabox.height)
                ))

    final = BytesIO()
    escritor.write(final)
    final.seek(0)
    return final



@app.post("/generar-cuenta-cobro")
async def generar_cuenta_cobro(gastos: str = Form(...)):

    try:
        datos = json.loads(gastos)

        if not isinstance(datos, list) or not datos:
            raise ValueError("No hay gastos para generar la cuenta de cobro.")

        total = sum(
            Decimal(str(gasto["total_valor"]))
            for gasto in datos
        ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

        fechas = [
            convertir_fecha(gasto["fecha"])
            for gasto in datos
        ]

        fecha_documento = max(fechas)

        # Crear PDF
        salida = BytesIO()

        documento = SimpleDocTemplate(
            salida,
            pagesize=letter,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm
        )

        estilos = getSampleStyleSheet()

        titulo = ParagraphStyle(
            "Titulo",
            parent=estilos["Title"],
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            fontSize=16,
            spaceAfter=25
        )

        centrado = ParagraphStyle(
            "Centrado",
            parent=estilos["Normal"],
            alignment=TA_CENTER,
            fontSize=11,
            leading=16
        )

        normal = ParagraphStyle(
            "NormalCustom",
            parent=estilos["Normal"],
            fontSize=10,
            leading=15,
            alignment=TA_LEFT
        )

        contenido = []

        # Fecha y ciudad
        contenido.append(
            Paragraph(
                f"Floridablanca, {fecha_espanol(fecha_documento)}",
                normal
            )
        )

        contenido.append(Spacer(1, 1.2 * cm))

        # Encabezado
        contenido.append(
            Paragraph("CUENTA DE COBRO", titulo)
        )

        contenido.append(
            Paragraph("<b>CAMPUSLANDS S.A.S. BIC</b>", centrado)
        )

        contenido.append(
            Paragraph("NIT: 901.628.406-1", centrado)
        )

        contenido.append(Spacer(1, 0.7 * cm))

        contenido.append(
            Paragraph("<b>DEBE A:</b>", centrado)
        )

        contenido.append(
            Paragraph(
                "<b>ALEXANDRA MARCELA VILLAMIZAR JAIMES</b>",
                centrado
            )
        )

        contenido.append(
            Paragraph("C.C. 1.098.809.270", centrado)
        )

        contenido.append(Spacer(1, 1.2 * cm))

        # Concepto general
        conceptos = "; ".join(
            escape(str(gasto["concepto"]))
            for gasto in datos
        )

        fechas_texto = ", ".join(
            sorted({
                fecha.strftime("%d-%m-%Y")
                for fecha in fechas
            })
        )

        texto_total = dinero_letras(total)

        contenido.append(
            Paragraph(
                f"La suma de <b>{texto_total} "
                f"(${total:,.0f})</b>, por concepto de "
                f"{conceptos}, correspondientes a los días "
                f"{fechas_texto}.",
                normal
            )
        )

        contenido.append(Spacer(1, 0.8 * cm))

        # Tabla de gastos
        filas = [
            [
                "Fecha",
                "ID soporte",
                "Concepto",
                "Valor"
            ]
        ]

        for indice, gasto in enumerate(datos, start=1):

            fecha = convertir_fecha(gasto["fecha"])

            concepto = Paragraph(
                escape(str(gasto["concepto"])),
                normal
            )

            valor = Decimal(
                str(gasto["total_valor"])
            ).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP
            )

            filas.append([
                fecha.strftime("%d-%m-%Y"),
                str(indice),
                concepto,
                f"${valor:,.0f}"
            ])

        filas.append([
            "",
            "",
            Paragraph("<b>TOTAL</b>", normal),
            f"${total:,.0f}"
        ])

        tabla = Table(
            filas,
            colWidths=[
                2.5 * cm,
                2 * cm,
                9 * cm,
                2.5 * cm
            ],
            repeatRows=1
        )

        tabla.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("GRID", (0, 0), (-1, -1), 0.7, colors.black),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (1, -1), "CENTER"),
            ("ALIGN", (3, 1), (3, -1), "RIGHT"),
            ("BACKGROUND", (0, -1), (-1, -1), colors.whitesmoke),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5)
        ]))

        contenido.append(tabla)

        contenido.append(Spacer(1, 1.2 * cm))

        contenido.append(
            Paragraph("Atentamente,", normal)
        )

        contenido.append(Spacer(1, 1.5 * cm))

        contenido.append(
            Paragraph(
                "<b>Alexandra Marcela Villamizar Jaimes</b><br/>"
                "C.C. 1.098.809.270",
                normal
            )
        )

        documento.build(contenido)

        salida.seek(0)
        pdf_final = unir_soportes(salida, datos)
        return StreamingResponse(
            pdf_final,
            media_type="application/pdf",
            headers={
                "Content-Disposition":
                    'attachment; filename="Cuenta_de_Cobro.pdf"'
            }
        )

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
