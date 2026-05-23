import requests
from dotenv import load_dotenv
import os
import json

# Cargar variables del .env
load_dotenv()

API_KEY = os.getenv("TMDB_API_KEY")

# Endpoint
url = "https://api.themoviedb.org/3/movie/top_rated"

params = {
    "api_key": API_KEY,
    "language": "en-US",
    "page": 1
}

# Request
response = requests.get(url, params=params)

# Convertir a JSON
data = response.json()

# Mostrar títulos
print("\nPELÍCULAS ENCONTRADAS:\n")

for movie in data["results"]:
    print(movie["title"])

# Guardar JSON crudo
output_path = "data/raw/tmdb/top_rated.json"

with open(output_path, "w", encoding="utf-8") as file:
    json.dump(data, file, indent=4, ensure_ascii=False)

print(f"\nJSON guardado en: {output_path}")