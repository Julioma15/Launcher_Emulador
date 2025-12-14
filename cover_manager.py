# -*- coding: utf-8 -*-
import requests
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import io

COVER_W, COVER_H = 360, 540

STEAMGRID_URL = "https://www.steamgriddb.com/api/v2"

class CoverManager:
    def __init__(self, base_dir: Path, api_key: str = None):
        self.base_dir = base_dir
        self.covers_dir = (base_dir / "covers")
        self.covers_dir.mkdir(exist_ok=True)

        # API Key
        self.api_key = api_key

        # Headers para SteamGridDB
        self.headers = {
            "Authorization": f"Bearer {self.api_key}"
        } if self.api_key else {}

    # ----------------------------
    # Limpieza para nombre de archivo
    # ----------------------------
    def _sanitize(self, name: str) -> str:
        return ''.join(ch for ch in name if ch.isalnum() or ch in (' ','-','_')).strip().replace(' ','_')

    def cover_path_for(self, title: str) -> Path:
        return self.covers_dir / f"{self._sanitize(title)}.png"

    # ----------------------------
    # Limpiar nombre antes de buscar en SteamGridDB
    # ----------------------------
    def clean_title(self, title: str) -> str:
        # Quitar todo lo que esté entre paréntesis → regiones, idiomas, versiones
        cleaned = re.sub(r"\([^)]*\)", "", title)

        # Reemplazar guiones
        cleaned = cleaned.replace("–", " ").replace("-", " ")

        # Colapsar espacios
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        return cleaned

    # --------------------------------------------------------------
    #  ensure_cover → descarga portada o crea placeholder
    # --------------------------------------------------------------
    def ensure_cover(self, title: str) -> str:
        path = self.cover_path_for(title)

        # Usar si ya existe
        if path.exists():
            return str(path)

        # Intentar portada automática
        if self.api_key:
            cleaned = self.clean_title(title)
            img = self.fetch_from_steamgriddb(cleaned)

            if img:
                img.save(path, "PNG")
                return str(path)

        # Fallback → placeholder
        img = self.placeholder(title)
        img.save(path, "PNG")
        return str(path)

    # --------------------------------------------------------------
    #  Descargar desde SteamGridDB
    # --------------------------------------------------------------
    def fetch_from_steamgriddb(self, title: str):
        """
        Busca el juego por nombre y descarga un grid vertical (600x900) estático y SFW.
        Docs: /search/autocomplete y /grids/game/{gameId}
        """
        try:
            if not self.api_key:
                return None

            # 1) Buscar el juego por nombre
            search_url = f"{STEAMGRID_URL}/search/autocomplete/{requests.utils.quote(title)}"
            resp = requests.get(search_url, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                print("SGDB search error:", resp.status_code, resp.text[:200])
                return None

            results = resp.json().get("data", [])
            if not results:
                # Si no hay match exacto, intenta sin signos de puntuación extra
                alt = title.replace("!", "").replace(":", " ")
                if alt != title:
                    search_url = f"{STEAMGRID_URL}/search/autocomplete/{requests.utils.quote(alt)}"
                    resp = requests.get(search_url, headers=self.headers, timeout=10)
                    if resp.status_code == 200:
                        results = resp.json().get("data", [])
                if not results:
                    return None

            game_id = results[0]["id"]

            # 2) Obtener GRIDS (portadas) del juego
            #    Preferimos vertical 600x900, estático, no nsfw/humor/epilepsy
            params = {
                "dimensions": "600x900",
                "types": "static",
                "nsfw": "false",
                "humor": "false",
                "epilepsy": "false",
                # Puedes probar estilos alternativos; no todos los juegos tienen todos:
                # "styles": "alternate,material,no_logo,white_logo",
                "mimes": "image/png,image/jpeg",
                "limit": 50,
                "page": 0,
            }
            grids_url = f"{STEAMGRID_URL}/grids/game/{game_id}"
            resp2 = requests.get(grids_url, headers=self.headers, params=params, timeout=15)
            if resp2.status_code != 200:
                print("SGDB grids error:", resp2.status_code, resp2.text[:200])
                return None

            data = resp2.json()
            covers = data.get("data", []) or []
            if not covers:
                # Fallback: sin filtrar dimensiones (quizá solo hay otras medidas)
                resp3 = requests.get(grids_url, headers=self.headers, timeout=15)
                if resp3.status_code == 200:
                    covers = resp3.json().get("data", []) or []
                if not covers:
                    return None

            # 3) Elegir “mejor” grid:
            #    - Prioriza 600x900 si existe
            #    - Si no, busca la más cercana a 2:3 (vertical) y con voto/score alto
            def aspect_ok(item):
                w, h = item.get("width", 0), item.get("height", 0)
                return h > w and w > 0 and h > 0

            best = None
            # Prioridad 1: match exacto 600x900
            for c in covers:
                if c.get("width") == 600 and c.get("height") == 900:
                    best = c; break

            # Prioridad 2: cualquier vertical “bonita”
            if not best:
                verticals = [c for c in covers if aspect_ok(c)]
                # Ordena por votos/score si existe, luego por resolución
                verticals.sort(key=lambda x: (x.get("score", 0), x.get("height", 0)*x.get("width", 0)), reverse=True)
                if verticals:
                    best = verticals[0]

            # Fallback total: primer resultado
            if not best and covers:
                best = covers[0]

            if not best or "url" not in best:
                return None

            # 4) Descargar y redimensionar
            img_url = best["url"]
            img_bytes = requests.get(img_url, timeout=15).content
            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            img = img.resize((COVER_W, COVER_H), Image.Resampling.LANCZOS)
            return img

        except Exception as e:
            print("SteamGridDB exception:", e)
            return None
 

    


    # --------------------------------------------------------------
    #  Placeholder
    # --------------------------------------------------------------
    def placeholder(self, title: str):
        img = Image.new('RGB', (COVER_W, COVER_H), (24,28,34))
        d = ImageDraw.Draw(img)

        # Gradiente
        for y in range(COVER_H):
            shade = 24 + int(36 * (y/COVER_H))
            d.line([(0,y),(COVER_W,y)], fill=(shade, shade+3, shade+8))

        # Borde
        d.rectangle([2,2,COVER_W-3,COVER_H-3], outline=(60,120,220), width=3)

        title = title.replace('_',' ').strip()

        # Fuente
        try:
            font = ImageFont.truetype('arial.ttf', 42)
        except:
            font = ImageFont.load_default()

        # Partir texto en líneas
        words = title.split()
        lines = []
        line = ''

        for w in words:
            test = (line + ' ' + w).strip()
            if d.textlength(test, font=font) <= COVER_W - 40:
                line = test
            else:
                if line:
                    lines.append(line)
                line = w
        if line:
            lines.append(line)

        # Centrado vertical
        total_h = sum(d.textbbox((0,0), ln, font=font)[3] for ln in lines) + (len(lines)-1)*6
        y = (COVER_H - total_h)//2

        for ln in lines:
            w = d.textlength(ln, font=font)
            x = (COVER_W - int(w))//2
            d.text((x,y), ln, font=font, fill=(230,234,240))
            y += d.textbbox((0,0), ln, font=font)[3] + 6

        return img
