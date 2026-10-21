# Automatización de legalizaciones internas

**Requerimientos para desarrollo | 21 de octubre de 2026**

## 1. Objetivo

Automatizar el diligenciamiento de cuatro plantillas Excel a partir de soportes documentales (principalmente PDF y JPEG), conservando su estructura y fórmulas. El proceso debe identificar, clasificar y registrar cada gasto, validar sus soportes y generar los archivos finales de legalización.

## 2. Plantillas y clasificación

| **Plantilla** | **Gastos que comprende** |
|---|---|
| Gestión comercial | Gastos internos del equipo, como transportes y alimentación durante actividades comerciales. |
| Relaciones públicas | Gastos destinados a clientes: invitaciones a desayunos, almuerzos o cenas, souvenirs y obsequios. |
| Viáticos | Gastos de desplazamiento o viaje que correspondan a la legalización de viáticos, de acuerdo con la plantilla base. |
| Herramientas | Facturas de herramientas o servicios pagados durante el mes; algunas requieren conversión de USD a COP. |

## 3. Flujo general de procesamiento

1. Recibir la plantilla Excel correspondiente y los soportes del periodo (PDF, JPEG u otros formatos que se definan).
2. Leer cada soporte, extraer sus datos y determinar a qué plantilla o categoría corresponde.
3. Validar la información contra el soporte y registrar los datos en las celdas previstas, sin alterar el diseño ni las fórmulas.
4. Vincular cada gasto con su comprobante, aplicar las reglas especiales para cuentas de cobro y moneda extranjera, cuando correspondan.
5. Ordenar y consolidar los registros según el criterio definido para cada plantilla; generar el Excel diligenciado y el PDF de soportes.
6. Identificar datos ausentes, soportes ilegibles o inconsistencias para revisión humana, sin inventar información.

## 4. Campos obligatorios en Excel

Completar todos los campos que exija cada plantilla, incluyendo, cuando existan: fecha de factura, nombre del emisor, concepto o descripción, número de factura, observaciones y valor del gasto.

Las observaciones deben relacionar la actividad con la cuenta contable que le corresponda. Deben respetarse los formatos, validaciones y cálculos propios de cada archivo.

## 5. Reglas de negocio especiales

### 5.1 Transportes (taxi, DiDi y similares)

Los gastos de transporte que requieran cuenta de cobro deben estar respaldados por ese documento. En el Excel se debe referenciar la cuenta de cobro, no únicamente el recibo del viaje.

Para el caso indicado, se utilizará la cuenta de cobro de Alexandra Villamizar, según el formato que se proporcione.

### 5.2 Servicios contratados a terceros

Cuando el servicio lo preste una persona externa diferente, debe adjuntarse la cuenta de cobro de dicha persona y su RUT.

El sistema debe advertir cuando falte cualquiera de estos soportes y evitar asignar automáticamente los datos de Alexandra a terceros.

### 5.3 Herramientas y facturas en USD

Consolidar las facturas pagadas durante el mes.

Si una factura está expresada en USD, calcular su equivalente en COP usando la TRM correspondiente a la fecha de generación/emisión de la factura, con base en una fuente verificable.

Registrar, según permita la plantilla:

- El valor original en USD.
- La TRM utilizada.
- El valor convertido a COP.

Documentar la fecha y fuente de la tasa para trazabilidad.

## 6. Restricciones y validaciones

- No modificar, eliminar, sobrescribir ni reemplazar fórmulas existentes en las plantillas Excel.
- No cambiar nombres de hojas, encabezados, columnas, estilos o estructura del archivo base, salvo autorización expresa.
- No duplicar facturas o comprobantes ya registrados; identificar posibles duplicados.
- No completar con suposiciones campos que estén vacíos, ilegibles o ambiguos; marcarlos para validación.
- Verificar que el valor registrado y el comprobante asociado coincidan, y que cada gasto tenga su clasificación y cuenta contable definidas.
- Mantener trazabilidad entre cada fila del Excel y su soporte dentro del PDF consolidado.

## 7. Entregables por procesamiento

- Archivo Excel diligenciado, conservando la plantilla original y todas sus fórmulas.
- Archivo PDF que agrupe los soportes correspondientes a los registros procesados.
- Cuenta(s) de cobro cuando aplique; para prestadores externos, anexar también el RUT requerido.
- Relación de novedades o errores por revisar (por ejemplo, soporte faltante, fecha ilegible o TRM no verificable), si se presentan.

## 8. Criterios de aceptación

La solución se considerará funcional cuando pueda procesar ejemplos reales de las cuatro plantillas, registrar correctamente la información verificable, mantener intactas las fórmulas, aplicar las reglas de cuentas de cobro y conversión monetaria, y entregar el Excel más su PDF de soportes correspondiente.

## 9. Definiciones por confirmar antes del desarrollo

- Compartir las cuatro plantillas Excel originales y un conjunto representativo de soportes PDF/JPEG.
- Indicar el catálogo de cuentas contables y el criterio exacto para asociar cada actividad con su cuenta.
- Precisar los campos y columnas obligatorias de cada plantilla, el orden de los soportes y la convención de nombres de los entregables.
- Confirmar el formato oficial de cuenta de cobro de Alexandra Villamizar y los casos exactos en que debe utilizarse.
- Definir qué TRM debe usarse cuando la fecha de la factura sea un día no hábil, y qué fuente oficial se tomará como referencia.
- Aclarar cómo manejar impuestos, cargos, descuentos y redondeos en conversiones USD/COP si aparecen en las facturas.
