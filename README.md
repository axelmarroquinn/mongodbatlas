# ETL con MongoDB Atlas — Entretenimiento y Finanzas

Proyecto Final — Bases de Datos II  
Universidad Mariano Gálvez de Guatemala  
Ingeniería en Sistemas | Sección A | Jornada Sabatina

---

## Descripción

Pipeline ETL completo que extrae, transforma y unifica datos de tres fuentes públicas sobre películas, taquilla y premios Oscar, cargándolos en MongoDB Atlas para análisis mediante Aggregation Pipelines.

---

## Fuentes de datos

| Fuente | Tipo | Datos |
|---|---|---|
| TMDB API | REST API | Cast, género, director, sinopsis, `imdb_id` |
| TMDB 5000 Movies | CSV (Kaggle) | Presupuesto, recaudación, géneros, países |
| TMDB 5000 Credits | CSV (Kaggle) | Cast completo, crew, directores |
| The Oscar Award | CSV (Kaggle) | Nominaciones y ganadores desde 1927 |

---

## Estructura del proyecto

```
mongodbatlas/
│
├── data/
│   ├── raw/
│   │   ├── tmdb/               ← top_rated.json (TMDB API)
│   │   ├── boxoffice/          ← tmdb_5000_movies.csv, tmdb_5000_credits.csv
│   │   └── oscars/             ← the_oscar_award.csv
│   └── processed/
│       └── merged/             ← directores.json, movies_merged.json
│
├── scripts/
│   └── extraction/
│       └── test_tmdb.py        ← primer script de extracción TMDB
│
├── etl.py                      ← pipeline ETL principal
├── .env                        ← credenciales (no incluido en repo)
├── .gitignore
└── requirements.txt
```

---

## Esquema de la base de datos

### Colección `peliculas`

```json
{
  "_id": "tt0111161",
  "titulo": "The Shawshank Redemption",
  "anio": 1994,
  "duracion_min": 142,
  "generos": ["Drama", "Crime"],
  "idioma_original": "en",
  "pais_produccion": "US",
  "puntuacion": 8.7,
  "director_id": "dir_00000",
  "cast": [
    { "actor": "Tim Robbins", "personaje": "Andy Dufresne", "orden": 1 }
  ],
  "taquilla": {
    "presupuesto_usd": 25000000,
    "recaudacion_mundial_usd": 58300000,
    "roi_porcentaje": 133.2
  },
  "premios": {
    "ganados_total": 21,
    "nominaciones_total": 35,
    "oscars": [
      { "anio_ceremonia": 1995, "categoria": "Best Picture", "resultado": "nominated" }
    ]
  },
  "fuentes": { "tmdb_id": 278, "imdb_id": "tt0111161" },
  "metadata": { "fecha_carga": "2026-05-23T00:00:00Z", "fuentes_usadas": ["TMDB_CSV", "Credits_CSV", "Oscars_CSV", "TMDB_API"] }
}
```

### Colección `directores`

```json
{
  "_id": "dir_00000",
  "nombre": "Frank Darabont"
}
```

**Decisiones de modelado:**
- `taquilla`, `premios`, `cast` → **embebidos** (siempre se consultan junto con la película)
- `directores` → **referenciados** (un director aparece en múltiples películas, permite usar `$lookup`)

---

## Tecnologías

- Python 3.13
- pandas
- pymongo
- requests
- python-dotenv
- MongoDB Atlas (tier M0 Free)
- MongoDB Compass

---

## Autores

**Axel Ivan Salvatierra Marroquín**  
Carné: 0900-23-1649  

**Carlos Humberto Interiano Garzona**  
Carné: 0900-23-1399  


Bases de Datos II — Séptimo Semestre
