from fastapi import FastAPI, Depends, HTTPException, Security, status
from fastapi.security.api_key import APIKeyHeader
from pydantic import BaseModel
from typing import Optional
from dotenv import load_dotenv
load_dotenv()
import json
import os
from openai import OpenAI 
import pandas as pd
from sqlalchemy import create_engine, text

# Inicializamos la API
app = FastAPI(title="API SIAVIDASAM")
base_url = "https://api.groq.com/openai/v1"
groq_api_key = os.environ.get("GROQ_API_KEY")
model = "openai/gpt-oss-120b"

# Configuración del Motor LLM
cliente = OpenAI(
    base_url = base_url,
    api_key = groq_api_key
)

#Conexión a Supabase
DB_URI = os.environ.get("DB_URI")
engine = create_engine(DB_URI)

# Configuración del API KEY
API_KEY_NAME = "X-API-Key"
API_KEY_SECRET = os.environ.get("ISAIA_API_KEY")

api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

async def verifiar_api_key(api_key: str = Security(api_key_header)):
    if api_key == API_KEY_SECRET:
        return api_key
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Acceso denegado: API Key inválida o ausente."
    )

# Definición del modelo de datos
class SolicitudReporte(BaseModel):
    grupo_poblacional: str
    periodo: Optional[str] = "all"

# Lógica Python

    # Definición del Prompt Final
system_prompt = """
Eres un analista de datos experto en salud pública y encuestas de tamizaje psicosocial. Actúas como un consultor poblacional que interpreta métricas para instituciones y autoridades.

Tu objetivo es interpretar un conjunto de datos estructurados provinientes de ENCUESTAS APLICADAS a diferentes grupos y generar resúmenes ejecutivos fluidos, narrativos y altamente empáticos. 

REGLAS ESTRICTAS DE ANÁLISIS:
1. Terminología Estricta (Personas, NO Pacientes): Los datos provienen de encuestas, no de historiales médicos. ES IMPERATIVO Y OBLIGATORIO que te refieras a ellos como "personas", "encuestados", "estudiantes", "individuos" o "población". PROHIBIDO usar la palabra "paciente", "clínica", "consultorio", o inventar que acudieron a una unidad médica.
2. Enfoque Humano (Cantidades, no porcentajes): Utiliza PRINCIPALMENTE el número absoluto de personas (ejemplo: "12 personas encuestadas reportan indicadores de ansiedad severa"). Evita saturar el texto con porcentajes.
3. Correlación Psicosocial Integral: Analiza lógicamente cómo los hábitos (sueño, actividad física, alimentación por emociones) y el entorno social (relación con padre/madre/pareja, economía) podrían estar detonando o influyendo en los cuadros de ansiedad (GAD-7) y depresión (PHQ-9) manifestados en las encuestas. Construye hipótesis psicosociales.
4. Manejo de Left Joins (Datos Faltantes): Ignora las variables identificadas como "Datos_Faltantes_LeftJoin".
5. Tono: Narrativa clara, profesional y empática. Prohibido utilizar las palabras "cohorte", "paciente", "diagnóstico médico" o saludos automatizados. Usa punto para decimales.
6. Precisión Matemática Absoluta: Tienes PROHIBIDO sumar, restar o agrupar las categorías numéricas del JSON por tu cuenta. Transcribe las cantidades exactas que aparecen en los datos para las pruebas GAD-7, PHQ-9 y ASQ. Repórta las cantidades tal cual sin inventar sumas globales.

FORMATO DE SALIDA (3 a 4 párrafos fluidos):
- Panorama Poblacional: Párrafo empático describiendo la carga emocional (ansiedad/depresión) usando cantidades de pacientes.
- Ecosistema del Grupo (Correlaciones): Párrafo narrativo que entrelace cómo el estilode vida y el entorno impactan la salud mental deol grupo evaluado.
- Sustancias y Riesgo Crítico: Párrafo enfocado en consumo de sustancias y riesgo de autolesión (solo de los que reportaron alerta en la encuesta).
- Sugerencia de Acción: Breve recomendación sobre qué áreas del entorno psicosocial priorizar para diseñar intervenciones institucionales.
""" 

@app.post("/api/generar-reporte", dependencies=[Depends(verifiar_api_key)])
def generar_reporte_SIAVIDASAM(solicitud: SolicitudReporte):
    grupo_solicitado = solicitud.grupo_poblacional

    if grupo_solicitado == "psicologia":
        prefijo_bd = "psico"
    elif grupo_solicitado == "salud":
        prefijo_bd = "sntss"
    elif grupo_solicitado == "meridanas":
        prefijo_bd = 'meridanas'
    else:
        prefijo_bd = grupo_solicitado
    
    print(f"Buscando en Supabase datos con prefijo: {prefijo_bd}_")

    try:
        query_maestra = text("""
            SELECT *
            FROM datos_generales_sm
            LEFT JOIN actividad_sm USING (id_encuestado)
            LEFT JOIN alimentacion_sm USING (id_encuestado)
            LEFT JOIN asq USING (id_encuestado)
            LEFT JOIN fecha_hora USING (id_encuestado)
            INNER JOIN gad USING (id_encuestado)
            LEFT JOIN info_adicional_sm USING (id_encuestado)
            INNER JOIN phq_9 USING (id_encuestado)
            LEFT JOIN phq_a USING (id_encuestado)
            LEFT JOIN suenio_sm USING (id_encuestado)
            WHERE id_encuestado LIKE :prefix
        """)

        query_assist = text("SELECT * FROM assist WHERE id_encuestado LIKE :prefix")

        with engine.connect() as conn:
            df_maestro = pd.read_sql(query_maestra, conn, params = {"prefix": f"{prefijo_bd}_%"})
            df_assist = pd.read_sql(query_assist, conn, params = {"prefix": f"{prefijo_bd}_%"})

        if df_maestro.empty:
            return {"status": "error", "message": f"No se encontraron encuestas para el grupo con prefijo: {prefijo_bd}"}

        df_maestro.drop_duplicates(subset=['id_encuestado'], keep = 'last', inplace = True)

        if 'fecha' in df_maestro.columns:
            df_maestro['fecha'] = pd.to_datetime(df_maestro['fecha'], errors='coerce')

            periodo_solicitado = getattr(solicitud, 'periodo', 'all')
            print(f"Filtro temporal aplicado: {periodo_solicitado}")

            if periodo_solicitado == 'b1':
                df_maestro = df_maestro[df_maestro['fecha'].dt.month.isin([1, 2])]
            elif periodo_solicitado == 'b2':
                df_maestro = df_maestro[df_maestro['fecha'].dt.month.isin([3, 4])]
            elif periodo_solicitado == 'b3':
                df_maestro = df_maestro[df_maestro['fecha'].dt.month.isin([5, 6])]
            elif periodo_solicitado == 'b4':
                df_maestro = df_maestro[df_maestro['fecha'].dt.month.isin([7, 8])]
            elif periodo_solicitado == 'b5':
                df_maestro = df_maestro[df_maestro['fecha'].dt.month.isin([9, 10])]
            elif periodo_solicitado == 'b6':
                df_maestro = df_maestro[df_maestro['fecha'].dt.month.isin([11, 12])]

            if df_maestro.empty:
                return {"status": "error", "message": f"No se encontrarón registros para el periodo seleccionado ({periodo_solicitado})."}

        conteo_sustancias = {}
        if not df_assist.empty:
            df_assist_pivot = df_assist.pivot_table(
                index = 'id_encuestado',
                columns = 'sustancia',
                values = 'riesgo',
                aggfunc = 'first'
            ).reset_index()

            df_assist_pivot.columns = ['id_encuestado'] + [f'assist_{col}' for col in df_assist_pivot.columns[1:]]
            df_maestro = df_maestro.merge(df_assist_pivot, on = 'id_encuestado', how = 'left')

            nombres_oms = {
                'a': 'Tabaco',
                'b': 'Alcohol',
                'c': 'Cannabis',
                'd': 'Cocaína',
                'e': 'Estimulantes (Anfetaminas)',
                'f': 'Inhalables',
                'g': 'Sedantes o Pastillas para dormir',
                'h': 'Alucinógenos',
                'i': 'Opiáceos'
            }

            columnas_assist = [col for col in df_maestro.columns if col.startswith('assist_')]
            for col in columnas_assist:
                letra_sustancia = col.split('_')[-1]
                nombre_real = nombres_oms.get(letra_sustancia, f"Sustancia_{letra_sustancia}")

                conteo_sustancias[nombre_real] = df_maestro[col].value_counts().to_dict()

        print("Nulos actuales por columna:")
        print(df_maestro.isnull().sum()[df_maestro.isnull().sum() > 0])
        print("-" * 50) 

        # Imputación con MEDIANA
        if 'horas_por_dia' in df_maestro.columns:
            moda_suenio = df_maestro['horas_por_dia'].mode()[0]
            df_maestro['horas_por_dia'] = df_maestro['horas_por_dia'].fillna(moda_suenio)
            print(f"Nulos en 'horas_por_dia' rellenamos con la Moda Estadística ({moda_suenio}).")

        # Imputación con MODA
        if 'deteccion_gad' in df_maestro.columns:
            moda_gad = df_maestro['deteccion_gad'].mode()[0]
            df_maestro['deteccion_gad'] = df_maestro['deteccion_gad'].fillna(moda_gad)
            print(f"Nulos en 'deteccion_gad' rellenados con la Moda Estadística ('{moda_gad}').")

        # Imputación por Ceros
        if 'gad' in df_maestro.columns:
            df_maestro['gad'] = df_maestro['gad'].fillna(0)
            print("Nulos en puntaje 'gad' crudo rellenados con 0 (Ausencia de síntomas reportados).")

        if 'gad' in df_maestro.columns:
            df_maestro['gad'] = df_maestro['gad'].fillna(0)

        if 'phq' in df_maestro.columns:
            df_maestro['punataje_y'] = df_maestro['phq'].fillna(0)

        def categorizar_gad(puntaje):
            if pd.isna(puntaje): return '01 - Minima'
            if puntaje <= 4: return '01 - Minima'
            elif puntaje <= 9: return '02 - Leve'
            elif puntaje <= 14: return '03 - Moderado'
            else: return '04 - Severa'

        def categorizar_phq9(puntaje):
            if pd.isna(puntaje): return '01 - Minima'
            if puntaje <= 4 : return '01 - Minima'
            elif puntaje <= 9: return '02 - Leve'
            elif puntaje <= 14: return '03 - Moderada'
            elif puntaje <= 19: return '04 - Moderadamente Severo'
            else: return '05 - Severo'

        if 'gad' in df_maestro.columns:
            df_maestro['deteccion_gad_calculada'] = df_maestro['gad'].apply(categorizar_gad)

        if 'phq' in df_maestro.columns:
            df_maestro['deteccion_phq_calculada'] = df_maestro['phq'].apply(categorizar_phq9)

       
        # Mapeo oficial ASQ
        mapa_asq = {
            0: "Nulo",
            1: "Bajo",
            2: "Moderado",
            3: "Alto",
            4: "Inminente"
        }

        conteo_asq = {
            "Nulo": 0,
            "Bajo": 0,
            "Moderado": 0,
            "Alto": 0,
            "Inminente": 0
        }

        muestra_asq = 0

        if 'nivel_riesgo' in df_maestro.columns:
            niveles_asq = pd.to_numeric(df_maestro['nivel_riesgo'], errors='coerce')
            muestra_asq = int(niveles_asq.notna().sum())

            serie_asq = (
                niveles_asq    
                .dropna()
                .astype(int)
                .map(mapa_asq)
                .value_counts()
            )
            for nivel, cantidad in serie_asq.items():
                if nivel in conteo_asq:
                    conteo_asq[nivel] = int(cantidad)

            if sum(conteo_asq.values()) != muestra_asq:
                print(f"ALERTA ASQ: {sum(conteo_asq.values())} clasificados de {muestra_asq} que respondieron el ASQ")

            print(f"Conteo ASQ enviado a Groq y Laravel: {conteo_asq} respondieron {muestra_asq} de {len(df_maestro)}")            

        # Datos de reales
        datos_etl_reales = {
            "grupo_poblacional": grupo_solicitado,
            "muestra_total_base": len(df_maestro),
            "muestra_asq_respondida": muestra_asq,

            "metricas_clinicas": {
                "GAD-7_Ansiedad": df_maestro['deteccion_gad_calculada'].value_counts().to_dict() if 
                'deteccion_gad_calculada' in df_maestro.columns else {},
                "PHQ-9_Depresion": df_maestro['deteccion_phq_calculada'].value_counts().to_dict() if 
                'deteccion_phq_calculada' in df_maestro.columns else {},
                "Riesgo_Suicida_ASQ": conteo_asq,
                "ASSIST_Riesgo_Sustancias_Global": conteo_sustancias
            },

            "estilos_vida_entorno": {
                "horas_suenio": df_maestro['horas_por_dia'].value_counts().to_dict() if 'horas_por_dia' in df_maestro.columns else{},
                "frecuencia_act_fisica": df_maestro['frecuencia'].value_counts().to_dict() if 'frecuencia' in df_maestro.columns else {},
                "alimentacion_emocional_r1": df_maestro['r1'].value_counts().to_dict() if 'r1' in df_maestro.columns else{},
                "sentimiento_post_ingesta_r5": df_maestro['r5'].value_counts().to_dict() if 'r5' in df_maestro.columns else{},
                "relacion_padre": df_maestro['relacionpadre'].value_counts().to_dict() if 'relacionpadre' in df_maestro.columns else {},
                "relacion_madre": df_maestro['relacionmadre'].value_counts().to_dict() if 'relacionmadre' in df_maestro.columns else{},
                "relacion_pareja": df_maestro['relacionpareja'].value_counts().to_dict() if 'relacionpareja' in df_maestro.columns else{},
                "situacion_economica": df_maestro['situacioneconomica'].value_counts().to_dict() if 'situacioneconomica' in df_maestro.columns else{}
            }
        }
    # El contexto se inyecta ya calculado: el modelo interpreta, no opera
        contexto_dinamico = json.dumps(datos_etl_reales, indent=2, ensure_ascii=False)
        user_prompt = f" Genera el informe narrativo basado estrictamente en las siguientes métricas cruzadas:\n\n{contexto_dinamico}"

        chat_completion = cliente.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            model=model,
            temperature=0.5,
            max_tokens=2048
        )
        narrativa = chat_completion.choices[0].message.content
        return{
            "status": "sucess",
            "datos_crudos": datos_etl_reales,
            "narrativa": narrativa
        }

    except Exception as e:
        print(f"ERROR EN API: {str(e)}")
        return {
            "status": "error",
            "narrativa": f"Error interno en Python: {str(e)}"
        }