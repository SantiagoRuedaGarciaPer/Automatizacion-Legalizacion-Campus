# Automatización de legalizaciones

Bot de Telegram que registra gastos a partir de fotos o documentos de facturas y genera los archivos de legalización: la plantilla Excel diligenciada, el PDF de soportes y la cuenta de cobro cuando aplica.

Se compone de un flujo de **n8n**, un servicio en **Python (FastAPI)** que genera los archivos y una base de datos **MySQL**.

## Funcionalidades

- Recibe facturas por Telegram como foto o documento.
- Extrae los datos con un modelo de IA (OpenRouter) y asigna cuenta contable y plantilla.
- Pide por Telegram los datos que no pudo identificar.
- Guarda cada gasto y su soporte en MySQL, y rechaza duplicados (mismo proveedor, número y fecha).
- Diligencia las plantillas **Gestión Comercial**, **Relaciones Públicas** y **Viáticos** (hasta 27 gastos por archivo).
- Genera una cuenta de cobro, con los soportes anexos, para los gastos sin NIT (registrados como `-`).

## Arquitectura

```mermaid
flowchart LR
    U[Usuario] <--> T[Telegram]
    T <--> N[n8n]
    N --> C[CloudConvert]
    N --> O[OpenRouter]
    N <--> M[(MySQL)]
    N <--> G[generador-excel<br/>FastAPI]
    G --> M
```

| Servicio | Función | Puerto local |
|---|---|---|
| `n8n` | Orquesta el flujo | 5678 |
| `generador-excel` | Genera Excel y PDF | 8000 |
| `mysql` | Gastos, soportes y plantillas | 3307 |
| `ngrok` | URL pública para el webhook de Telegram | — |

## Estructura del repositorio

```
.
├── Excel/                        # Plantillas FOFC-01
├── Legalizaciones Telegram.json  # Flujo de n8n
├── SCHEMA.sql                    # Tablas, evento de limpieza y carga de plantillas
└── docker/
    ├── docker-compose.yml
    ├── .env                      # Variables de la base de datos
    └── python/                   # Servicio FastAPI
```

## Requisitos

- Docker y Docker Compose
- Un bot de Telegram (creado con [@BotFather](https://t.me/BotFather))
- Cuenta de [ngrok](https://ngrok.com/) con un dominio
- API key de [OpenRouter](https://openrouter.ai/)
- API key de [CloudConvert](https://cloudconvert.com/)

## Instalación

### 1. Clonar

```bash
git clone https://github.com/SantiagoRuedaGarciaPer/Automatizacion-Legalizacion-Campus.git
cd Automatizacion-Legalizacion-Campus
```

### 2. Configurar

Crea o edita `docker/.env`:

```env
DB_HOST=mysql
DB_PORT=3306
DB_USER=root
DB_PASSWORD=<tu_contraseña>
NGROK_AUTHTOKEN=<tu_token>
```

En `docker/docker-compose.yml` ajusta:

- `NGROK_AUTHTOKEN`: usa `${NGROK_AUTHTOKEN}`.
- `N8N_HOST`, `WEBHOOK_URL` y `--url`: tu dominio de ngrok.
- El volumen que termina en `:/files`: una carpeta de tu equipo.
- La contraseña del `healthcheck` de MySQL: debe coincidir con `DB_PASSWORD`.

### 3. Levantar los servicios

```bash
cd docker
docker compose up -d --build
```

### 4. Cargar la base de datos

Cuando MySQL haya iniciado, desde la carpeta `docker`:

```bash
docker cp ../SCHEMA.sql mysql:/tmp/SCHEMA.sql
docker exec mysql sh -c 'mysql -uroot -p$MYSQL_ROOT_PASSWORD --force < /tmp/SCHEMA.sql'
```

`--force` permite continuar aunque la base `legalizaciones` ya exista.

> **Precaución:** ejecútalo solo en la instalación inicial. El script contiene sentencias `DELETE` que borran los gastos y las plantillas guardadas.

### 5. Importar el flujo en n8n

1. Abre `http://localhost:5678` (o tu dominio de ngrok).
2. Instala el nodo comunitario `@cloudconvert/n8n-nodes-cloudconvert`.
3. Importa `Legalizaciones Telegram.json`.
4. Configura las credenciales de Telegram, CloudConvert y MySQL (host `mysql`, puerto `3306`, base `legalizaciones`).
5. En el nodo **HTTP Request** que llama a OpenRouter, pon tu API key.
6. Activa el flujo.

## Uso

**Registrar un gasto:** envía al bot la foto o el archivo de la factura. Si faltan datos, responde el formulario que te envía.

**Generar una legalización:** envía cualquier mensaje de texto y elige la plantilla. El bot devuelve el Excel, el PDF de soportes y, si hay gastos sin NIT, la cuenta de cobro.

## API del generador

| Método y ruta | Entrada | Salida |
|---|---|---|
| `POST /generar` | `multipart`: `archivo`, `plantilla`, `gastos` (JSON), `encabezado` (JSON, opcional) | Excel |
| `POST /unir-soportes` | JSON: `{"archivos": [{"nombre", "mimeType", "contenido"}]}` (base64) | PDF |
| `POST /generar-cuenta-cobro` | `multipart`: `gastos` (JSON) | PDF |

`plantilla` admite `Gestion Comercial`, `Relaciones Publicas` o `Viaticos`. La documentación interactiva está en `http://localhost:8000/docs`.

## Retención de datos

Un evento mensual de MySQL elimina los gastos con más de 40 días de registrados, junto con sus soportes. Descarga las legalizaciones antes de ese plazo.

## Limitaciones conocidas

- El PDF de soportes consulta siempre los de **Viáticos**, sin importar la plantilla elegida.
- El control de "factura del mes pasado" no rechaza facturas antiguas: solo las fechadas después del día 5 del mes siguiente.
- El encabezado del Excel no se diligencia desde el flujo, aunque la API lo admite.
- La plantilla **Herramientas** y la conversión de USD a COP aún no están implementadas.
- El beneficiario de la cuenta de cobro está fijo en el código.

## Requerimientos

El alcance funcional esperado está en [docs/REQUERIMIENTOS.md](docs/REQUERIMIENTOS.md).
