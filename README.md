# ISAIA API — Motor de Análisis Psicosocial con IA

Microservicio backend desarrollado en **FastAPI (Python)** para el sistema **ISAIA** (*Información de Salud Mental Analizada con IA*), en colaboración con **CentroGeo**. Se encarga de extraer, limpiar y cruzar encuestas de salud mental desde **Supabase (PostgreSQL)** y generar resúmenes ejecutivos narrativos mediante **Groq LLM**.

## Funcionalidades principales
* **Pipeline ETL:** Cruce de tablas (`LEFT JOIN` / `INNER JOIN`), deduplicación por encuestado, filtrado por bimestre (`b1`–`b6` o `all`) e imputación de valores faltantes (moda estadística y ceros clínicos).
* **Instrumentos procesados:** Ansiedad (**GAD-7**), Depresión (**PHQ-9**), Riesgo Suicida (**ASQ — Código 100**, niveles 0 a 4) y Consumo de Sustancias (**ASSIST**).
* **Generación narrativa:** Interpretación contextualizada de métricas clínicas, hábitos de vida y entorno social mediante IA.
* **Seguridad:** Autenticación por cabecera `X-API-Key` y gestión de credenciales mediante variables de entorno.

## Requisitos previos
* **Python** 3.10 o superior
* Acceso a base de datos **PostgreSQL / Supabase**
* API Key de **Groq**

## Instalación

1. Clona el repositorio e ingresa a la carpeta:
   ```bash
   git clone [https://github.com/DiegoMont2002/SIAVIDASAM-api.git]                    (https://github.com/DiegoMont2002/SIAVIDASAM-api.git)
   cd SIAVIDASAM-api

1. Crea y activa un entorno virtual(opcional pero recomendado):
   python3 -m venv venv
   source venv/bin/activate   # En Windows: venv\Scripts\activate
2. Instala las dependencias:
   python3 -m pip install -r requirements.txt
3. Crea un archivo **.env** en la raíz del proyecto con tus credenciales:
   GROQ_API_KEY="tu_api_key_de_groq"
   DB_URI="postgresql://usuario:password@host:puerto/postgres"
   ISAIA_API_KEY="tu_clave_secreta_compartida_con_laravel"

## Ejecución del servidor
Inicia el microservicio en el puerto 8001:
  uvicorn main:app --reload --port 8001

* **URL local:** http://127.0.0.1:8001
* **Endpoint principal:** POST /api/generar-reporte (requiere header X-API-KEY)
