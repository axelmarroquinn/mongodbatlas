"""
ETL - Proyecto Final BD2
Temática: Entretenimiento y Finanzas
Fuentes: TMDB CSV + Credits CSV + Oscars CSV + TMDB API
Destino: MongoDB Atlas
"""

import os
import json
import ast
import requests
import pandas as pd
from datetime import datetime
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

# -- CONFIGURACIÓN --
TMDB_TOKEN  = os.getenv("TMDB_TOKEN")
MONGO_URI   = os.getenv("MONGO_URI")
DB_NAME     = "bd2_entretenimiento"

MOVIES_CSV  = "data/raw/boxoffice/tmdb_5000_movies.csv"
CREDITS_CSV = "data/raw/boxoffice/tmdb_5000_credits.csv"
OSCARS_CSV  = "data/raw/oscars/the_oscar_award.csv"


# =============================================================
# PASO 1 — EXTRACCIÓN
# =============================================================

def extraer_movies():
    """Lee el CSV principal de películas."""
    print("[1/6] Leyendo tmdb_5000_movies.csv...")
    df = pd.read_csv(MOVIES_CSV)
    print(f"      {len(df)} filas cargadas.")
    return df


def extraer_credits():
    """Lee el CSV de cast y crew."""
    print("[2/6] Leyendo tmdb_5000_credits.csv...")
    df = pd.read_csv(CREDITS_CSV)
    print(f"      {len(df)} filas cargadas.")
    return df


def extraer_oscars():
    """Lee el CSV de premios Oscar."""
    print("[3/6] Leyendo the_oscar_award.csv...")
    df = pd.read_csv(OSCARS_CSV)
    print(f"      {len(df)} filas cargadas.")
    return df


def extraer_imdb_id(tmdb_id: int) -> str | None:
    """
    Consulta la API de TMDB para obtener el imdb_id de una película.
    Retorna el imdb_id o None si falla.
    """
    url = f"https://api.themoviedb.org/3/movie/{tmdb_id}/external_ids"
    headers = {"Authorization": f"Bearer {TMDB_TOKEN}"}
    try:
        r = requests.get(url, headers=headers, timeout=5)
        if r.status_code == 200:
            return r.json().get("imdb_id")
    except Exception:
        pass
    return None


# =============================================================
# PASO 2 — LIMPIEZA
# =============================================================

def parsear_json_col(valor):
    """
    Convierte un string tipo JSON (como los de genres, cast, crew)
    a una lista de Python. Retorna lista vacía si falla.
    """
    try:
        return ast.literal_eval(valor)
    except Exception:
        return []


def limpiar_movies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpieza del dataframe de películas:
    - Elimina filas con título o fecha nulos
    - Rellena nulos de overview y tagline
    - Convierte release_date a datetime
    - Parsea columnas JSON (genres, production_countries)
    - Descarta columnas que no usaremos
    """
    print("[4/6] Limpiando movies...")

    # Eliminar filas críticas sin datos
    df = df.dropna(subset=["title", "release_date"])

    # Rellenar nulos no críticos
    df["overview"]  = df["overview"].fillna("")
    df["tagline"]   = df["tagline"].fillna("")
    df["runtime"]   = df["runtime"].fillna(0).astype(int)

    # Convertir fecha
    df["release_date"] = pd.to_datetime(df["release_date"], errors="coerce")
    df = df.dropna(subset=["release_date"])

    # Parsear columnas JSON anidadas
    df["genres"]               = df["genres"].apply(parsear_json_col)
    df["production_countries"] = df["production_countries"].apply(parsear_json_col)

    # Extraer solo los nombres de géneros
    df["generos"] = df["genres"].apply(
        lambda lista: [g["name"] for g in lista if "name" in g]
    )

    # Extraer código ISO del primer país de producción
    df["pais_produccion"] = df["production_countries"].apply(
        lambda lista: lista[0]["iso_3166_1"] if lista else "N/A"
    )

    # Extraer año
    df["anio"] = df["release_date"].dt.year.astype(int)

    # Columnas finales que conservamos
    columnas = [
        "id", "title", "original_title", "anio", "runtime",
        "overview", "generos", "original_language", "pais_produccion",
        "budget", "revenue", "vote_average", "vote_count", "popularity"
    ]
    df = df[columnas].rename(columns={
        "title":             "titulo",
        "original_title":    "titulo_original",
        "runtime":           "duracion_min",
        "overview":          "sinopsis",
        "original_language": "idioma_original",
        "vote_average":      "puntuacion",
        "vote_count":        "votos",
    })

    print(f"      {len(df)} filas después de limpieza.")
    return df


def limpiar_credits(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extrae del CSV de créditos:
    - Los primeros 5 actores del cast (nombre, personaje, orden)
    - El director del crew (job == 'Director')
    """
    print("      Procesando credits (cast y directores)...")

    registros = []
    for _, row in df.iterrows():
        cast_raw = parsear_json_col(row["cast"])
        crew_raw = parsear_json_col(row["crew"])

        # Top 5 actores ordenados por 'order'
        cast_limpio = sorted(cast_raw, key=lambda x: x.get("order", 99))[:5]
        cast_final = [
            {
                "actor":     c.get("name", ""),
                "personaje": c.get("character", ""),
                "orden":     c.get("order", 0)
            }
            for c in cast_limpio
        ]

        # Director: primer miembro del crew con job == 'Director'
        director = next(
            (c.get("name", "") for c in crew_raw if c.get("job") == "Director"),
            None
        )

        registros.append({
            "movie_id": row["movie_id"],
            "cast":     cast_final,
            "director": director,
        })

    return pd.DataFrame(registros)


def limpiar_oscars(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpieza del CSV de Oscars:
    - Normaliza el título de la película a minúsculas para el merge
    - Renombra columnas al esquema del proyecto
    - Filtra solo categorías principales
    """
    print("      Procesando oscars...")

    df = df.dropna(subset=["film"])
    df["film_lower"] = df["film"].str.strip().str.lower()

    df = df.rename(columns={
        "year_film":      "anio_pelicula",
        "year_ceremony":  "anio_ceremonia",
        "category":       "categoria",
        "name":           "nominado",
        "winner":         "ganador",
    })

    return df[[
        "anio_pelicula", "anio_ceremonia", "categoria",
        "nominado", "film", "film_lower", "ganador"
    ]]


# =============================================================
# PASO 3 — DATA MERGE
# =============================================================

def construir_directores(credits_df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    Crea la colección de directores únicos.
    Retorna el DataFrame de directores y un dict nombre -> _id interno.
    """
    print("      Construyendo colección directores...")

    directores_unicos = (
        credits_df["director"]
        .dropna()
        .unique()
    )

    directores = []
    nombre_a_id = {}
    for i, nombre in enumerate(directores_unicos):
        doc_id = f"dir_{i:05d}"
        directores.append({
            "_id":    doc_id,
            "nombre": nombre,
        })
        nombre_a_id[nombre] = doc_id

    return pd.DataFrame(directores), nombre_a_id


def agrupar_oscars_por_pelicula(oscars_df: pd.DataFrame) -> dict:
    """
    Construye un dict { titulo_lower -> lista de docs oscar }
    para hacer lookup eficiente durante el merge.
    """
    agrupado = {}
    for _, row in oscars_df.iterrows():
        key = row["film_lower"]
        if key not in agrupado:
            agrupado[key] = {"ganados_total": 0, "nominaciones_total": 0, "oscars": []}

        agrupado[key]["nominaciones_total"] += 1
        if row["ganador"]:
            agrupado[key]["ganados_total"] += 1

        agrupado[key]["oscars"].append({
            "anio_ceremonia": int(row["anio_ceremonia"]),
            "categoria":      row["categoria"],
            "resultado":      "winner" if row["ganador"] else "nominated",
            "nominado":       row["nominado"],
        })

    return agrupado


def merge_completo(
    movies_df:    pd.DataFrame,
    credits_df:   pd.DataFrame,
    oscars_dict:  dict,
    nombre_a_id:  dict,
) -> list[dict]:
    """
    Une las tres fuentes en una lista de documentos listos para MongoDB.
    Para cada película:
      - Toma los datos base de movies_df
      - Agrega cast y director_id desde credits_df
      - Agrega premios desde oscars_dict
      - Consulta la API de TMDB para obtener el imdb_id (usado como _id)
    """
    print("[5/6] Ejecutando Data Merge...")

    # Preparar credits como dict { movie_id -> row }
    credits_index = credits_df.set_index("movie_id").to_dict("index")

    documentos_peliculas = []
    documentos_directores_vistos = set()

    total = len(movies_df)
    for i, (_, movie) in enumerate(movies_df.iterrows(), 1):
        if i % 100 == 0 or i == 1:
            print(f"      Procesando película {i}/{total}...")

        tmdb_id = int(movie["id"])

        # -- Obtener imdb_id desde la API --
        imdb_id = extraer_imdb_id(tmdb_id)
        doc_id  = imdb_id if imdb_id else f"tmdb_{tmdb_id}"

        # -- Cast y director desde credits --
        credito = credits_index.get(tmdb_id, {})
        cast     = credito.get("cast", [])
        director = credito.get("director", None)
        dir_id   = nombre_a_id.get(director) if director else None

        # -- Oscars: buscar por título normalizado --
        titulo_lower  = movie["titulo"].strip().lower()
        datos_premios = oscars_dict.get(titulo_lower, None)

        premios_doc = None
        if datos_premios:
            premios_doc = {
                "ganados_total":      datos_premios["ganados_total"],
                "nominaciones_total": datos_premios["nominaciones_total"],
                "oscars":             datos_premios["oscars"],
            }

        # -- Taquilla --
        budget  = int(movie["budget"])  if movie["budget"]  else 0
        revenue = int(movie["revenue"]) if movie["revenue"] else 0
        roi     = round((revenue - budget) / budget * 100, 2) if budget > 0 else None

        taquilla_doc = {
            "presupuesto_usd":          budget,
            "recaudacion_mundial_usd":  revenue,
            "roi_porcentaje":           roi,
        }

        # -- Documento final --
        documento = {
            "_id":             doc_id,
            "titulo":          movie["titulo"],
            "titulo_original": movie["titulo_original"],
            "anio":            int(movie["anio"]),
            "duracion_min":    int(movie["duracion_min"]),
            "sinopsis":        movie["sinopsis"],
            "generos":         movie["generos"],
            "idioma_original": movie["idioma_original"],
            "pais_produccion": movie["pais_produccion"],
            "puntuacion":      float(movie["puntuacion"]),
            "votos":           int(movie["votos"]),
            "director_id":     dir_id,
            "cast":            cast,
            "taquilla":        taquilla_doc,
            "premios":         premios_doc,
            "fuentes": {
                "tmdb_id":  tmdb_id,
                "imdb_id":  imdb_id,
            },
            "metadata": {
                "fecha_carga":    datetime.utcnow().isoformat() + "Z",
                "fuentes_usadas": ["TMDB_CSV", "Credits_CSV", "Oscars_CSV", "TMDB_API"],
            }
        }

        documentos_peliculas.append(documento)

    print(f"      {len(documentos_peliculas)} documentos construidos.")
    return documentos_peliculas


# =============================================================
# PASO 4 — CARGA A ATLAS
# =============================================================

def cargar_a_atlas(
    documentos_peliculas: list[dict],
    documentos_directores: list[dict],
):
    """
    Inserta los documentos en MongoDB Atlas.
    Usa insert_many con ordered=False para no abortar si hay un _id duplicado.
    """
    print("[6/6] Cargando a MongoDB Atlas...")

    client = MongoClient(MONGO_URI)
    db     = client[DB_NAME]

    # -- Directores --
    col_dir = db["directores"]
    col_dir.drop()
    if documentos_directores:
        col_dir.insert_many(documentos_directores, ordered=False)
        print(f"      {len(documentos_directores)} directores insertados.")

    # -- Películas --
    col_pel = db["peliculas"]
    col_pel.drop()
    if documentos_peliculas:
        # Insertar en lotes de 500 para no saturar la conexión
        lote = 500
        for inicio in range(0, len(documentos_peliculas), lote):
            col_pel.insert_many(
                documentos_peliculas[inicio:inicio + lote],
                ordered=False
            )
            print(f"      Insertados {min(inicio + lote, len(documentos_peliculas))}/{len(documentos_peliculas)}...")

    print(f"\n✅ Carga completa.")
    print(f"   Base de datos : {DB_NAME}")
    print(f"   peliculas     : {col_pel.count_documents({})} documentos")
    print(f"   directores    : {col_dir.count_documents({})} documentos")

    client.close()


# =============================================================
# MAIN
# =============================================================

def main():
    print("=" * 55)
    print("  ETL — BD2 Entretenimiento y Finanzas")
    print("=" * 55)

    # EXTRACCIÓN
    movies_raw  = extraer_movies()
    credits_raw = extraer_credits()
    oscars_raw  = extraer_oscars()

    # LIMPIEZA
    movies_df  = limpiar_movies(movies_raw)
    credits_df = limpiar_credits(credits_raw)
    oscars_df  = limpiar_oscars(oscars_raw)

    # ESTRUCTURAS DE APOYO PARA EL MERGE
    directores_df, nombre_a_id = construir_directores(credits_df)
    oscars_dict                = agrupar_oscars_por_pelicula(oscars_df)

    # DATA MERGE
    documentos_peliculas = merge_completo(
        movies_df, credits_df, oscars_dict, nombre_a_id
    )

    # CARGA
    cargar_a_atlas(
        documentos_peliculas,
        directores_df.to_dict("records")
    )


if __name__ == "__main__":
    main()
