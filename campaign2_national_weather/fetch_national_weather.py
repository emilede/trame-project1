#!/usr/bin/env python3
"""
NOAA National Weather Data Collector
=====================================
Fetches forecast data from multiple locations across the US
to build a national temperature dataset.

This creates a grid of sample points and fetches forecast data
for each, suitable for visualization.

Usage:
    python national_weather.py
    python national_weather.py --output weather_data.json
"""

# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)))))


import os
import requests
import json
import argparse
import time
from datetime import datetime
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed


HEADERS = {
    "User-Agent": f"(weather-viz-thesis, {os.environ.get('NWS_CONTACT', 'you@example.com')})",
    "Accept": "application/geo+json"
}

BASE_URL = "https://api.weather.gov"

# Sample cities across the US for good geographic coverage
# These give us ~50 data points with good distribution
SAMPLE_LOCATIONS = [
    # West Coast
    {"name": "Seattle", "lat": 47.6062, "lon": -122.3321},
    {"name": "Portland", "lat": 45.5152, "lon": -122.6784},
    {"name": "San Francisco", "lat": 37.7749, "lon": -122.4194},
    {"name": "Los Angeles", "lat": 34.0522, "lon": -118.2437},
    {"name": "San Diego", "lat": 32.7157, "lon": -117.1611},
    
    # Mountain West
    {"name": "Boise", "lat": 43.6150, "lon": -116.2023},
    {"name": "Salt Lake City", "lat": 40.7608, "lon": -111.8910},
    {"name": "Denver", "lat": 39.7392, "lon": -104.9903},
    {"name": "Albuquerque", "lat": 35.0844, "lon": -106.6504},
    {"name": "Phoenix", "lat": 33.4484, "lon": -112.0740},
    {"name": "Las Vegas", "lat": 36.1699, "lon": -115.1398},
    
    # Northern Plains
    {"name": "Billings", "lat": 45.7833, "lon": -108.5007},
    {"name": "Fargo", "lat": 46.8772, "lon": -96.7898},
    {"name": "Minneapolis", "lat": 44.9778, "lon": -93.2650},
    {"name": "Sioux Falls", "lat": 43.5460, "lon": -96.7313},
    
    # Central
    {"name": "Omaha", "lat": 41.2565, "lon": -95.9345},
    {"name": "Kansas City", "lat": 39.0997, "lon": -94.5786},
    {"name": "Oklahoma City", "lat": 35.4676, "lon": -97.5164},
    {"name": "Dallas", "lat": 32.7767, "lon": -96.7970},
    {"name": "Houston", "lat": 29.7604, "lon": -95.3698},
    {"name": "San Antonio", "lat": 29.4241, "lon": -98.4936},
    
    # Midwest
    {"name": "Chicago", "lat": 41.8781, "lon": -87.6298},
    {"name": "Detroit", "lat": 42.3314, "lon": -83.0458},
    {"name": "Indianapolis", "lat": 39.7684, "lon": -86.1581},
    {"name": "St Louis", "lat": 38.6270, "lon": -90.1994},
    {"name": "Milwaukee", "lat": 43.0389, "lon": -87.9065},
    
    # South
    {"name": "New Orleans", "lat": 29.9511, "lon": -90.0715},
    {"name": "Memphis", "lat": 35.1495, "lon": -90.0490},
    {"name": "Nashville", "lat": 36.1627, "lon": -86.7816},
    {"name": "Atlanta", "lat": 33.7490, "lon": -84.3880},
    {"name": "Jacksonville", "lat": 30.3322, "lon": -81.6557},
    {"name": "Miami", "lat": 25.7617, "lon": -80.1918},
    {"name": "Tampa", "lat": 27.9506, "lon": -82.4572},
    
    # East Coast
    {"name": "Charlotte", "lat": 35.2271, "lon": -80.8431},
    {"name": "Raleigh", "lat": 35.7796, "lon": -78.6382},
    {"name": "Washington DC", "lat": 38.9072, "lon": -77.0369},
    {"name": "Philadelphia", "lat": 39.9526, "lon": -75.1652},
    {"name": "New York", "lat": 40.7128, "lon": -74.0060},
    {"name": "Boston", "lat": 42.3601, "lon": -71.0589},
    {"name": "Pittsburgh", "lat": 40.4406, "lon": -79.9959},
    
    # Northeast
    {"name": "Buffalo", "lat": 42.8864, "lon": -78.8784},
    {"name": "Burlington", "lat": 44.4759, "lon": -73.2121},
    {"name": "Portland ME", "lat": 43.6591, "lon": -70.2568},
    
    # Alaska & Hawaii (optional - may need special handling)
    {"name": "Anchorage", "lat": 61.2181, "lon": -149.9003},
    {"name": "Honolulu", "lat": 21.3069, "lon": -157.8583},
]


def fetch_location_data(location: dict) -> Optional[dict]:
    """
    Fetch weather data for a single location.
    Returns dict with location info and temperature forecast.
    """
    name = location["name"]
    lat = location["lat"]
    lon = location["lon"]
    
    try:
        # Step 1: Get grid info
        points_url = f"{BASE_URL}/points/{lat},{lon}"
        response = requests.get(points_url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        points_data = response.json()
        
        props = points_data["properties"]
        office = props["gridId"]
        grid_x = props["gridX"]
        grid_y = props["gridY"]
        
        # Step 2: Get gridpoint forecast
        gridpoint_url = props["forecastGridData"]
        response = requests.get(gridpoint_url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        gridpoint_data = response.json()
        
        # Extract temperature series
        temp_data = gridpoint_data.get("properties", {}).get("temperature", {})
        temps = []
        for item in temp_data.get("values", []):
            valid_time = item.get("validTime", "")
            time_str = valid_time.split("/")[0] if "/" in valid_time else valid_time
            try:
                dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
                value = item.get("value")
                if value is not None:
                    temps.append({
                        "time": dt.isoformat(),
                        "temp_c": value,
                        "temp_f": round(value * 9/5 + 32, 1)
                    })
            except ValueError:
                continue
        
        return {
            "name": name,
            "lat": lat,
            "lon": lon,
            "office": office,
            "grid_x": grid_x,
            "grid_y": grid_y,
            "temperatures": temps,
            "fetched_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        print(f"  ✗ {name}: {e}")
        return None


def fetch_all_locations(locations: list, max_workers: int = 5) -> list:
    """
    Fetch weather data for all locations using thread pool.
    Respects rate limits with controlled concurrency.
    """
    results = []
    total = len(locations)
    
    print(f"Fetching data for {total} locations...")
    print("-" * 40)
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_loc = {
            executor.submit(fetch_location_data, loc): loc 
            for loc in locations
        }
        
        for i, future in enumerate(as_completed(future_to_loc), 1):
            loc = future_to_loc[future]
            try:
                result = future.result()
                if result:
                    results.append(result)
                    print(f"  ✓ [{i}/{total}] {loc['name']}: {len(result['temperatures'])} temps")
                else:
                    print(f"  ✗ [{i}/{total}] {loc['name']}: No data")
            except Exception as e:
                print(f"  ✗ [{i}/{total}] {loc['name']}: {e}")
            
            # Small delay to be nice to the API
            time.sleep(0.1)
    
    return results


def get_current_temps(results: list) -> list:
    """
    Extract the most current temperature for each location.
    Useful for a "current conditions" map.
    """
    current = []
    now = datetime.now().astimezone()
    
    for loc in results:
        temps = loc.get("temperatures", [])
        if temps:
            # Find closest time to now
            closest = min(temps, key=lambda t: abs(
                datetime.fromisoformat(t["time"]) - now
            ))
            current.append({
                "name": loc["name"],
                "lat": loc["lat"],
                "lon": loc["lon"],
                "temp_f": closest["temp_f"],
                "temp_c": closest["temp_c"],
                "time": closest["time"]
            })
    
    return current


def print_summary(results: list):
    """Print a summary of collected data."""
    print("\n" + "=" * 60)
    print("COLLECTION SUMMARY")
    print("=" * 60)
    
    print(f"\nLocations collected: {len(results)}")
    
    current = get_current_temps(results)
    if current:
        temps = [c["temp_f"] for c in current]
        print(f"Temperature range: {min(temps):.1f}°F to {max(temps):.1f}°F")
        
        # Hottest and coldest
        hottest = max(current, key=lambda x: x["temp_f"])
        coldest = min(current, key=lambda x: x["temp_f"])
        print(f"Hottest: {hottest['name']} at {hottest['temp_f']}°F")
        print(f"Coldest: {coldest['name']} at {coldest['temp_f']}°F")
    
    # Total data points
    total_points = sum(len(r.get("temperatures", [])) for r in results)
    print(f"Total forecast data points: {total_points}")


def main():
    parser = argparse.ArgumentParser(description="Collect national weather data")
    parser.add_argument("--output", type=str, default="national_weather.json",
                       help="Output JSON file")
    parser.add_argument("--current-only", action="store_true",
                       help="Only save current temperatures (smaller file)")
    parser.add_argument("--workers", type=int, default=3,
                       help="Number of parallel requests (be nice to API)")
    args = parser.parse_args()
    
    print("=" * 60)
    print("NOAA National Weather Data Collector")
    print("=" * 60)
    print(f"Collecting from {len(SAMPLE_LOCATIONS)} locations\n")
    
    # Fetch all data
    results = fetch_all_locations(SAMPLE_LOCATIONS, max_workers=args.workers)
    
    # Print summary
    print_summary(results)
    
    # Save data
    if args.current_only:
        output_data = {
            "type": "current_conditions",
            "collected_at": datetime.now().isoformat(),
            "locations": get_current_temps(results)
        }
    else:
        output_data = {
            "type": "full_forecast",
            "collected_at": datetime.now().isoformat(),
            "locations": results
        }
    
    with open(args.output, "w") as f:
        json.dump(output_data, f, indent=2)
    
    print(f"\nData saved to {args.output}")
    print("=" * 60)


if __name__ == "__main__":
    main()