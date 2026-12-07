import os
import json

class GeoJSONService:
    def __init__(self):
        self.grid_points = []
        self._loaded = False
        
    def load_grid(self, cache_file: str):
        if self._loaded:
            return
        if not os.path.exists(cache_file):
            print(f"Warning: Grid cache file {cache_file} not found.")
            return
            
        with open(cache_file, 'r', encoding='utf-8') as f:
            try:
                self.grid_points = json.load(f)
                self._loaded = True
            except json.JSONDecodeError as e:
                print(f"Error parsing grid cache: {e}")

    def get_bbox_points_as_geojson(self, min_lat: float, max_lat: float, min_lon: float, max_lon: float) -> dict:
        features = []
        for pt in self.grid_points:
            lat = pt.get("latitude")
            lon = pt.get("longitude")
            if lat is None or lon is None:
                continue
                
            if min_lat <= lat <= max_lat and min_lon <= lon <= max_lon:
                features.append({
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [lon, lat]
                    },
                    "properties": pt
                })
                
        return {
            "type": "FeatureCollection",
            "features": features
        }

geojson_service = GeoJSONService()
