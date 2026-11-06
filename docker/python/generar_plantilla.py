
from io import BytesIO
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import load_workbook
import json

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
