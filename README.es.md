# Kuseki — Sièges Dormants

![Kuseki](docs/banner.svg)

Un centinela del desperdicio de puestos SaaS para
empleadores medianos (IDEA n.º 31 del programa de ideas de
ingresos de OVIA). Las empresas pagan por puesto, cada mes, por
software cuyos puestos se asignaron una vez y nunca se volvieron
a mirar. Kuseki lee la lista de puestos de una empresa,
marca el desperdicio puesto por puesto frente al uso real, y
produce los dos artefactos que una empresa necesita en una revisión
trimestral de software: un **registro de ahorros fechado** y
un **borrador de paquete de recuperación** listo para una
aprobación con un toque.

Solo biblioteca estándar de Python. Solo local: CSV de entrada,
archivos de salida, no se envía nada a ninguna parte.

## Qué marca

| Marca | Regla |
|---|---|
| Inactivo 30 / 60 / 90 | Sin inicio de sesión durante 30+, 60+, 90+ días (una marca por puesto, la banda más alta) |
| Nivel equivocado | Puesto de nivel de pago cuyas funciones usadas están cubiertas por completo por el nivel gratuito del producto |
| Salida | Titular del puesto marcado como `left`, el puesto sigue en la factura |
| Duplicado | Mismo titular, dos o más productos diferentes en la misma categoría |

El conjunto de funciones del nivel gratuito se deriva de la
propia entrada: el `tier_features` de las filas de nivel gratuito
de la empresa para ese producto. Si un producto no tiene ninguna
fila de nivel gratuito en la entrada, el nivel equivocado nunca
se adivina para él. La detección de duplicados necesita la
columna opcional `category`; sin ella, los duplicados tampoco se
adivinan nunca.

Regla de importes: el importe recuperable de una marca es el
coste mensual propio del puesto, tomado de la entrada. Un puesto
con varias marcas se cuenta **una sola vez** en el total de la
empresa: las marcas se solapan, los importes no se cuentan dos
veces.

## Formato de entrada

CSV con una fila de encabezado. Columnas requeridas:

```
firm, vendor, product, tier, seat_holder, last_sign_in_days_ago,
features_used, tier_features, monthly_cost_per_seat,
contract_renewal_date, status
```

Opcional: `category` (el trabajo que hace la herramienta —
`chat`, `design`, `crm`, …) activa la detección de duplicados.

- `features_used` / `tier_features`: listas separadas por punto
  y coma en la celda, p. ej. `messaging; huddles`.
- `last_sign_in_days_ago`: días enteros desde el último inicio
  de sesión del puesto. En blanco = desconocido, y el puesto no
  recibe marca de inactividad.
- `monthly_cost_per_seat`: el coste por puesto propio de la
  empresa. En blanco = el puesto se marca igualmente, pero queda
  excluido de todo total monetario.
- `contract_renewal_date`: `AAAA-MM-DD`. En blanco = sin entrada
  de renovación.
- `status`: `active` o `left`; cualquier otro valor se trata
  como desconocido.

**Regla de no invención:** un campo que el CSV deja en blanco
permanece desconocido en cada salida. Nada se estima, se supone
ni se rellena.

Véase `samples/seats-sample.csv`: dos empresas ficticias, 42
puestos, todos los tipos de marca representados, algunos campos
deliberadamente en blanco.

## Ejecución

```bash
python -m seat_sentinel samples/seats-sample.csv --out out
python -m seat_sentinel seats.csv --out out --today 2026-11-24
```

`--today` fija la fecha de referencia para la cuenta atrás de
renovaciones (por defecto: la fecha actual real).

Por empresa, tres archivos llegan al directorio de salida:

- `register-<firm>-<date>.md`: el registro de ahorros fechado:
  puestos vigilados, marcas por tipo, importes recuperables,
  cuenta atrás de renovaciones con el total recuperable
  vinculado a cada contrato.
- `register-<firm>-<date>.json`: el mismo registro, estructurado.
- `reclaim-pack-<firm>-<date>.md`: una línea de aprobación por
  puesto marcado (RECLAIM / DOWNGRADE TO FREE TIER / REMOVE
  DUPLICATE) en un formato neutral respecto a los proveedores,
  EN con una sección FR. Borrador interno; las cifras son los
  costes de entrada propios de la empresa.

## Pruebas

```bash
python -m pytest tests/ -q
```

Cubre cada tipo de marca, los umbrales de banda, el cálculo de
importes sin duplicar, la cuenta atrás de renovaciones y la
regla de no invención.

## Límites honestos

- **Prototipo.** Solo entrada CSV: aún no hay API de
  administración de proveedores en directo. La especificación de
  construcción en producción (IDEAS.md n.º 31) contempla primero
  conectores en Go contra dos fuentes de administración de
  proveedores; este prototipo prueba la lógica de marcas, el
  registro y el paquete sobre datos exportados.
- Los datos de inicio de sesión y de funciones valen lo que vale
  la exportación que produjo el CSV; el centinela lee, no
  verifica.
- Una marca de inactividad de 30 días es una invitación a
  revisar, no la prueba de que un puesto esté sin usar para
  siempre (personal de temporada, baja parental): por eso el
  paquete separa REVIEW THEN RECLAIM de RECLAIM, y por eso cada
  acción espera una marca humana.
- Las decisiones de compra, proveedor y personal quedan en la
  empresa, nunca en la máquina.
