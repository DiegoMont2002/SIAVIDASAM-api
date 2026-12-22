# ISAIA API — Motor de Análisis Psicosocial con IA

Microservicio desarrollado en **FastAPI** para el sistema **ISAIA** (*Información de Salud Mental Analizada con IA*), del Centro de Investigación en Ciencias de Información Geoespacial, subsede Yucatán.

Extrae las encuestas de tamizaje psicosocial desde la base de datos, las cruza y las depura, calcula los indicadores clínicos agregados y genera un resumen ejecutivo narrativo mediante un modelo de lenguaje. No expone datos individuales: todo lo que devuelve son frecuencias y porcentajes de grupo.

El sistema recibió inicialmente el nombre SIAVIDASAM, que se conserva en la dirección del repositorio.

---

## Qué hace

**Extracción y depuración.** Cruza once tablas por `id_encuestado`, elimina los registros duplicados conservando el más reciente e imputa los valores faltantes con la moda estadística de cada variable.

**Instrumentos que procesa.**

| Instrumento | Mide | Escala |
|---|---|---|
| GAD-7 | Ansiedad | Mínima · Leve · Moderada · Severa |
| PHQ-9 | Depresión | Mínima · Leve · Moderada · Moderadamente severa · Severa |
| ASQ (Código 100) | Riesgo suicida | Nulo · Bajo · Moderado · Alto · Inminente (0 a 4) |
| ASSIST | Consumo de sustancias | Bajo · Moderado · Alto, por sustancia |

**Filtrado temporal.** Por bimestre (`b1` a `b6`, o `all` para el histórico) y por año, de forma independiente: el año también acota el periodo histórico. La respuesta informa qué años tienen registros, de modo que la interfaz solo ofrezca periodos con datos.

**Narrativa.** Interpreta las métricas clínicas junto con los hábitos de vida y el entorno social, y redacta un panorama poblacional con sugerencias de acción.

**Autenticación.** Cabecera `X-API-Key` en cada petición. Las credenciales se leen de variables de entorno; el repositorio no contiene ninguna.

### Sobre el conteo del ASQ

El ASQ es el único instrumento que no responde toda la muestra. Los indicadores de riesgo suicida se calculan **solo sobre quienes lo respondieron**, no sobre el total del grupo: quien no contestó no se cuenta como «sin riesgo». La respuesta informa ambas cifras por separado, `muestra_total_base` y `muestra_asq_respondida`, y cualquier porcentaje de riesgo suicida debe dividirse entre la segunda.

---

## Requisitos

* **Python** 3.12 o superior (el desarrollo se realizó con 3.14.7)
* Una base de datos **PostgreSQL** (Supabase) o **MySQL** con el esquema de las encuestas
* Una clave de API de **Groq**

---

## Instalación

Clona el repositorio y entra en la carpeta:

```bash
git clone https://github.com/DiegoMont2002/SIAVIDASAM-api.git
cd SIAVIDASAM-api
```

Crea y activa un entorno virtual (recomendado):

```bash
python3 -m venv venv
source venv/bin/activate
```

En Windows, `venv\Scripts\activate`.

Instala las dependencias:

```bash
python3 -m pip install -r requirements.txt
```

Copia la plantilla de variables de entorno y complétala con tus credenciales:

```bash
cp .env.example .env
```

| Variable | Para qué sirve |
|---|---|
| `GROQ_API_KEY` | Clave de la API de Groq, que redacta la narrativa |
| `DB_URI` | Cadena de conexión a la base de datos |
| `ISAIA_API_KEY` | Clave compartida con la capa web; debe coincidir con su `FASTAPI_KEY` |

La cadena de conexión toma una de estas dos formas según el motor:

```
postgresql://usuario:password@host:5432/postgres
mysql+pymysql://usuario:password@host:3306/basededatos
```

El archivo `.env` está excluido del control de versiones y no debe subirse nunca. Para generar una clave compartida:

```bash
openssl rand -base64 48
```

---

## Ejecución

```bash
uvicorn main:app --reload --port 8001
```

El servicio queda en `http://127.0.0.1:8001`, con la documentación interactiva en `/docs`.

---

## La API

### `POST /api/generar-reporte`

Requiere la cabecera `X-API-Key`. Sin ella responde **403**.

**Cuerpo de la petición**

| Campo | Tipo | Obligatorio | Valores |
|---|---|---|---|
| `grupo_poblacional` | texto | sí | `salud`, `psicologia`, `meridanas` |
| `periodo` | texto | no | `all` (por omisión), `b1` … `b6` |
| `anio` | entero | no | Año de aplicación; sin él, todos |

Cada grupo corresponde a un prefijo del identificador de encuestado en la base: `salud` a `sntss_`, `psicologia` a `psico_` y `meridanas` a `meridanas_`.

**Ejemplo**

```bash
curl -X POST http://127.0.0.1:8001/api/generar-reporte \
  -H "X-API-Key: $ISAIA_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"grupo_poblacional":"salud","periodo":"b4","anio":2026}'
```

**Respuesta correcta**

```json
{
  "status": "success",
  "datos_crudos": {
    "muestra_total_base": 78,
    "muestra_asq_respondida": 11,
    "metricas_clinicas": { }
  },
  "narrativa": "Panorama poblacional — En la muestra de 78 personas…",
  "anios_disponibles": [2026]
}
```

**Cuando el periodo no tiene registros**

```json
{
  "status": "error",
  "message": "No se encontraron registros para el periodo seleccionado (b6).",
  "anios_disponibles": [2026]
}
```

El campo `anios_disponibles` viaja también en la respuesta de error, para que la interfaz conserve la lista de años aunque la consulta no devuelva datos.

---

## El esquema que espera

El proceso de extracción no descubre la estructura de la base: la da por supuesta. Necesita encontrar estas once tablas, todas con la columna `id_encuestado`:

```
datos_generales_sm   actividad_sm   alimentacion_sm   asq   fecha_hora
gad   info_adicional_sm   phq_9   phq_a   suenio_sm   assist
```

Las columnas que el cálculo lee por su nombre son `id_encuestado`, `nivel_riesgo`, `deteccion_gad`, `gad`, `phq`, `fecha`, `horas_por_dia`, `frecuencia`, `r1`, `r5`, `relacionpadre`, `relacionmadre`, `relacionpareja` y `situacioneconomica`. Las que falten no interrumpen el proceso, pero su indicador aparecerá vacío en el reporte.

Al migrar entre motores conviene tener presente que **MySQL sobre Linux distingue mayúsculas de minúsculas en los nombres de tabla**, mientras que PostgreSQL los convierte a minúsculas.

---

## Despliegue

El hospedaje compartido no admite procesos persistentes de Python, de modo que este microservicio se despliega en una plataforma de ejecución gestionada (Render, Railway o equivalente). El `Procfile` del repositorio declara el comando de arranque:

```
web: uvicorn main:app --host 0.0.0.0 --port $PORT
```

Las tres variables de entorno se cargan en el panel de la plataforma, nunca en el repositorio.

Dos consideraciones operativas. En los planes gratuitos el servicio se suspende tras un periodo de inactividad y tarda cerca de un minuto en volver a responder, así que conviene despertarlo antes de usarlo. Y si la base de datos vive detrás de un cortafuegos que filtra por dirección de origen, hará falta una dirección de salida fija, que esos planes no garantizan.

---

## Tecnologías

FastAPI · Uvicorn · SQLAlchemy · pandas · Pydantic · psycopg · PyMySQL · Groq (`openai/gpt-oss-120b`, a través del cliente compatible con OpenAI)

---

## Licencia y uso

Desarrollado como proyecto de residencia profesional en CentroGeo, subsede Yucatán. Los datos que procesa son información de salud mental y su tratamiento está sujeto a las disposiciones de la institución.
