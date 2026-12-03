#!/usr/bin/env python3
"""
NOAA Weather Data Fetcher
=========================
Fetches forecast data from the NWS API (api.weather.gov).

This script demonstrates how to:
1. Convert lat/lon to grid coordinates
2. Fetch 7-day forecast data (hourly and gridded)
3. Get current observations from nearby stations

Run this locally - the container's network doesn't allow api.weather.gov.

Usage:
    python weather_data.py
    python weather_data.py --lat 45.5152 --lon -122.6784
"""

# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)))))


import os
import requests
import json
import argparse
from datetime import datetime
from typing import Optional
from dataclasses import dataclass


# NWS API requires a User-Agent header
HEADERS = {
    "User-Agent": f"(weather-viz-thesis, {os.environ.get('NWS_CONTACT', 'you@example.com')})",
    "Accept": "application/geo+json"
}

BASE_URL = "https://api.weather.gov"


@dataclass
class GridLocation:
    """Represents a grid location from the NWS API."""
    office: str  # e.g., "PQR" for Portland
    grid_x: int
    grid_y: int
    city: str
    state: str
    forecast_url: str
    forecast_hourly_url: str
    forecast_grid_data_url: str
    observation_stations_url: str


def get_grid_location(lat: float, lon: float) -> GridLocation:
    """
    Convert lat/lon to NWS grid coordinates.
    
    The NWS divides the US into forecast offices, each with their own 2.5km grid.
    This call tells us which office and grid cell covers a given point.
    """
    url = f"{BASE_URL}/points/{lat},{lon}"
    print(f"Fetching grid location for ({lat}, {lon})...")
    
    response = requests.get(url, headers=HEADERS)
    response.raise_for_status()
    
    data = response.json()
    props = data["properties"]
    
    return GridLocation(
        office=props["gridId"],
        grid_x=props["gridX"],
        grid_y=props["gridY"],
        city=props.get("relativeLocation", {}).get("properties", {}).get("city", "Unknown"),
        state=props.get("relativeLocation", {}).get("properties", {}).get("state", "Unknown"),
        forecast_url=props["forecast"],
        forecast_hourly_url=props["forecastHourly"],
        forecast_grid_data_url=props["forecastGridData"],
        observation_stations_url=props["observationStations"]
    )


def get_gridpoint_data(grid: GridLocation) -> dict:
    """
    Fetch the raw gridpoint forecast data.
    
    This returns detailed time-series data for many variables:
    - temperature
    - dewpoint
    - relativeHumidity
    - windSpeed, windDirection
    - probabilityOfPrecipitation
    - quantitativePrecipitation
    - skyCover
    - and more...
    
    Each variable has a list of {validTime, value} pairs.
    validTime uses ISO 8601 duration format: "2024-01-15T10:00:00+00:00/PT1H"
    meaning "starting at 10:00 UTC, valid for 1 hour".
    """
    url = grid.forecast_grid_data_url
    print(f"Fetching gridpoint data from {grid.office} ({grid.grid_x}, {grid.grid_y})...")
    
    response = requests.get(url, headers=HEADERS)
    response.raise_for_status()
    
    return response.json()


def get_hourly_forecast(grid: GridLocation) -> dict:
    """
    Fetch the human-readable hourly forecast.
    
    This is similar to what you'd see on weather.gov - includes
    temperature, wind, short forecast text, icons, etc.
    """
    url = grid.forecast_hourly_url
    print(f"Fetching hourly forecast...")
    
    response = requests.get(url, headers=HEADERS)
    response.raise_for_status()
    
    return response.json()


def get_observation_stations(grid: GridLocation) -> list:
    """
    Get list of weather observation stations near this grid point.
    Returns station IDs sorted by distance.
    """
    url = grid.observation_stations_url
    print(f"Fetching nearby observation stations...")
    
    response = requests.get(url, headers=HEADERS)
    response.raise_for_status()
    
    data = response.json()
    stations = []
    
    for feature in data.get("features", []):
        props = feature.get("properties", {})
        coords = feature.get("geometry", {}).get("coordinates", [None, None])
        stations.append({
            "id": props.get("stationIdentifier"),
            "name": props.get("name"),
            "lon": coords[0],
            "lat": coords[1]
        })
    
    return stations


def get_latest_observation(station_id: str) -> Optional[dict]:
    """
    Get the latest weather observation from a station.
    
    Returns current conditions: temperature, humidity, wind, etc.
    """
    url = f"{BASE_URL}/stations/{station_id}/observations/latest"
    print(f"Fetching latest observation from {station_id}...")
    
    try:
        response = requests.get(url, headers=HEADERS)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as e:
        print(f"  Warning: Could not fetch from {station_id}: {e}")
        return None


def parse_temperature_series(gridpoint_data: dict) -> list:
    """
    Extract temperature time series from gridpoint data.
    
    Returns list of (datetime, temp_celsius) tuples.
    """
    props = gridpoint_data.get("properties", {})
    temp_data = props.get("temperature", {})
    
    temps = []
    for item in temp_data.get("values", []):
        # Parse the ISO duration format
        valid_time = item.get("validTime", "")
        # Format: "2024-01-15T10:00:00+00:00/PT1H"
        time_str = valid_time.split("/")[0] if "/" in valid_time else valid_time
        
        try:
            dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
            temps.append({
                "time": dt.isoformat(),
                "temp_c": item.get("value"),
                "temp_f": round(item.get("value", 0) * 9/5 + 32, 1) if item.get("value") is not None else None
            })
        except ValueError:
            continue
    
    return temps


def print_summary(grid: GridLocation, temps: list, observation: Optional[dict]):
    """Print a summary of the weather data."""
    print("\n" + "=" * 60)
    print(f"Weather Data for {grid.city}, {grid.state}")
    print(f"Forecast Office: {grid.office}")
    print(f"Grid: ({grid.grid_x}, {grid.grid_y})")
    print("=" * 60)
    
    # Current observation
    if observation:
        obs_props = observation.get("properties", {})
        current_temp = obs_props.get("temperature", {}).get("value")
        if current_temp is not None:
            current_temp_f = round(current_temp * 9/5 + 32, 1)
            print(f"\nCurrent Conditions:")
            print(f"  Temperature: {current_temp}°C ({current_temp_f}°F)")
            print(f"  Humidity: {obs_props.get('relativeHumidity', {}).get('value')}%")
            print(f"  Wind: {obs_props.get('windSpeed', {}).get('value')} m/s")
            print(f"  Conditions: {obs_props.get('textDescription')}")
    
    # Forecast summary
    if temps:
        print(f"\n7-Day Temperature Forecast ({len(temps)} data points):")
        print(f"  First: {temps[0]['time']} - {temps[0]['temp_f']}°F")
        print(f"  Last:  {temps[-1]['time']} - {temps[-1]['temp_f']}°F")
        
        # Find min/max
        valid_temps = [t['temp_f'] for t in temps if t['temp_f'] is not None]
        if valid_temps:
            print(f"  Range: {min(valid_temps)}°F to {max(valid_temps)}°F")


def save_data(filename: str, data: dict):
    """Save data to JSON file."""
    with open(filename, "w") as f:
        json.dump(data, f, indent=2, default=str)
    print(f"Saved to {filename}")


def main():
    parser = argparse.ArgumentParser(description="Fetch NOAA weather data")
    parser.add_argument("--lat", type=float, default=45.5152, help="Latitude")
    parser.add_argument("--lon", type=float, default=-122.6784, help="Longitude")
    parser.add_argument("--save", action="store_true", help="Save raw data to JSON files")
    args = parser.parse_args()
    
    print("=" * 60)
    print("NOAA Weather Data Fetcher")
    print("=" * 60)
    
    # Step 1: Get grid location
    grid = get_grid_location(args.lat, args.lon)
    print(f"  → Location: {grid.city}, {grid.state}")
    print(f"  → Office: {grid.office}, Grid: ({grid.grid_x}, {grid.grid_y})")
    
    # Step 2: Get gridpoint forecast data
    gridpoint_data = get_gridpoint_data(grid)
    
    # Step 3: Parse temperature data
    temps = parse_temperature_series(gridpoint_data)
    
    # Step 4: Get observation stations and current conditions
    stations = get_observation_stations(grid)
    observation = None
    if stations:
        print(f"  → Found {len(stations)} nearby stations")
        # Try first few stations until we get data
        for station in stations[:3]:
            observation = get_latest_observation(station["id"])
            if observation:
                break
    
    # Print summary
    print_summary(grid, temps, observation)
    
    # Save data if requested
    if args.save:
        print("\nSaving data...")
        save_data("grid_location.json", {
            "office": grid.office,
            "grid_x": grid.grid_x,
            "grid_y": grid.grid_y,
            "city": grid.city,
            "state": grid.state
        })
        save_data("gridpoint_data.json", gridpoint_data)
        save_data("temperature_series.json", temps)
        if observation:
            save_data("current_observation.json", observation)
    
    # Show available data layers
    props = gridpoint_data.get("properties", {})
    print("\nAvailable forecast layers:")
    layers = []
    for key, value in props.items():
        if isinstance(value, dict) and "values" in value:
            count = len(value.get("values", []))
            layers.append(f"  - {key}: {count} time points")
    for layer in sorted(layers):
        print(layer)
    
    print("\n" + "=" * 60)
    print("Done! Run with --save to export JSON files.")
    print("=" * 60)


if __name__ == "__main__":
    main()