#!/usr/bin/env python3
"""
NOAA Weather Visualization - Trame Application
===============================================
Interactive visualization of national weather forecast data.

Uses Trame for the web application framework and VTK for
interpolated temperature surface rendering via Delaunay triangulation.

Usage:
    python app.py
    python app.py --data national_weather.json
"""

# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)))))


import json
import argparse
from datetime import datetime

from trame.app import get_server
from trame.ui.vuetify3 import SinglePageLayout
from trame.widgets import vuetify3 as v3, vtk as vtk_widgets

import vtk


# -----------------------------------------------------------------------------
# Data Loading
# -----------------------------------------------------------------------------

def load_weather_data(filepath: str) -> dict:
    """Load weather data from JSON file."""
    with open(filepath, 'r') as f:
        return json.load(f)


def get_time_steps(data: dict) -> list:
    """
    Extract unique time steps across all locations.
    Returns sorted list of ISO timestamp strings.
    """
    times = set()
    for loc in data.get("locations", []):
        for temp in loc.get("temperatures", []):
            times.add(temp["time"])
    return sorted(list(times))


def get_temperatures_at_time(data: dict, time_str: str) -> list:
    """
    Get temperature values for all locations at a specific time.
    Returns list of dicts with lon, lat, temp_f, name.
    """
    points = []
    for loc in data.get("locations", []):
        temps = loc.get("temperatures", [])
        # Find temperature at this time
        for temp in temps:
            if temp["time"] == time_str:
                points.append({
                    "name": loc["name"],
                    "lon": loc["lon"],
                    "lat": loc["lat"],
                    "temp_f": temp["temp_f"],
                    "temp_c": temp["temp_c"]
                })
                break
        else:
            # If exact time not found, find closest
            if temps:
                target = datetime.fromisoformat(time_str)
                closest = min(temps, key=lambda t: abs(
                    datetime.fromisoformat(t["time"]) - target
                ))
                points.append({
                    "name": loc["name"],
                    "lon": loc["lon"],
                    "lat": loc["lat"],
                    "temp_f": closest["temp_f"],
                    "temp_c": closest["temp_c"]
                })
    return points


# -----------------------------------------------------------------------------
# VTK Pipeline
# -----------------------------------------------------------------------------

def create_lut(temp_min: float, temp_max: float) -> vtk.vtkLookupTable:
    """Create color lookup table - blue (cold) to red (hot)."""
    lut = vtk.vtkLookupTable()
    lut.SetNumberOfTableValues(256)
    lut.SetHueRange(0.667, 0.0)  # Blue to Red
    lut.SetSaturationRange(1.0, 1.0)
    lut.SetValueRange(1.0, 1.0)
    lut.SetTableRange(temp_min, temp_max)
    lut.Build()
    return lut


def create_scalar_bar(lut: vtk.vtkLookupTable) -> vtk.vtkScalarBarActor:
    """Create a scalar bar (color legend) for temperature."""
    scalar_bar = vtk.vtkScalarBarActor()
    scalar_bar.SetLookupTable(lut)
    scalar_bar.SetTitle("Temp (F)")
    scalar_bar.SetNumberOfLabels(6)
    scalar_bar.SetPosition(0.85, 0.1)
    scalar_bar.SetWidth(0.12)
    scalar_bar.SetHeight(0.8)
    
    title_prop = scalar_bar.GetTitleTextProperty()
    title_prop.SetFontSize(16)
    title_prop.SetColor(0, 0, 0)
    title_prop.SetBold(True)
    
    label_prop = scalar_bar.GetLabelTextProperty()
    label_prop.SetFontSize(14)
    label_prop.SetColor(0, 0, 0)
    
    return scalar_bar


def build_surface_polydata(weather_points: list) -> vtk.vtkPolyData:
    """Build polydata from weather points for the surface."""
    points = vtk.vtkPoints()
    temps = vtk.vtkFloatArray()
    temps.SetName("Temperature")
    temps.SetNumberOfComponents(1)
    
    # US continental bounds for filtering
    lon_min, lon_max = -130.0, -60.0
    lat_min, lat_max = 20.0, 55.0
    
    for p in weather_points:
        lon, lat = p["lon"], p["lat"]
        if lon_min <= lon <= lon_max and lat_min <= lat <= lat_max:
            points.InsertNextPoint(lon, lat, 0.0)
            temps.InsertNextValue(p["temp_f"])
    
    polydata = vtk.vtkPolyData()
    polydata.SetPoints(points)
    polydata.GetPointData().SetScalars(temps)
    
    return polydata


def build_station_polydata(weather_points: list) -> vtk.vtkPolyData:
    """Build polydata for station markers."""
    points = vtk.vtkPoints()
    temps = vtk.vtkFloatArray()
    temps.SetName("Temperature")
    
    lon_min, lon_max = -130.0, -60.0
    lat_min, lat_max = 20.0, 55.0
    
    for p in weather_points:
        lon, lat = p["lon"], p["lat"]
        if lon_min <= lon <= lon_max and lat_min <= lat <= lat_max:
            points.InsertNextPoint(lon, lat, 0.5)
            temps.InsertNextValue(p["temp_f"])
    
    polydata = vtk.vtkPolyData()
    polydata.SetPoints(points)
    polydata.GetPointData().SetScalars(temps)
    
    return polydata


# -----------------------------------------------------------------------------
# Trame Application
# -----------------------------------------------------------------------------

def create_app(data_file: str):
    """Create and configure the Trame application."""
    
    # Load data
    print(f"Loading data from {data_file}...")
    weather_data = load_weather_data(data_file)
    time_steps = get_time_steps(weather_data)
    print(f"Found {len(time_steps)} time steps")
    
    # Format time labels for display
    def format_time(iso_str):
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%a %m/%d %I%p")
    
    time_labels = [format_time(t) for t in time_steps]
    
    # Calculate temperature range from data
    all_temps = []
    for loc in weather_data.get("locations", []):
        for t in loc.get("temperatures", []):
            all_temps.append(t["temp_f"])
    
    temp_min = min(all_temps) - 5 if all_temps else 0
    temp_max = max(all_temps) + 5 if all_temps else 100
    print(f"Temperature range: {temp_min:.1f}F to {temp_max:.1f}F")
    
    # Get initial data
    initial_points = get_temperatures_at_time(weather_data, time_steps[0])
    print(f"Initial points: {len(initial_points)}")
    
    # Create lookup table
    lut = create_lut(temp_min, temp_max)
    
    # --- Surface Pipeline ---
    surface_polydata = build_surface_polydata(initial_points)
    
    delaunay = vtk.vtkDelaunay2D()
    delaunay.SetInputData(surface_polydata)
    delaunay.SetTolerance(0.001)
    delaunay.Update()
    
    surface_mapper = vtk.vtkPolyDataMapper()
    surface_mapper.SetInputConnection(delaunay.GetOutputPort())
    surface_mapper.SetLookupTable(lut)
    surface_mapper.SetScalarRange(temp_min, temp_max)
    surface_mapper.SetScalarModeToUsePointData()
    
    surface_actor = vtk.vtkActor()
    surface_actor.SetMapper(surface_mapper)
    
    # --- Station Markers Pipeline ---
    station_polydata = build_station_polydata(initial_points)
    
    sphere = vtk.vtkSphereSource()
    sphere.SetRadius(0.6)
    sphere.SetPhiResolution(12)
    sphere.SetThetaResolution(12)
    
    glyph = vtk.vtkGlyph3D()
    glyph.SetInputData(station_polydata)
    glyph.SetSourceConnection(sphere.GetOutputPort())
    glyph.SetScaleModeToDataScalingOff()
    glyph.Update()
    
    station_mapper = vtk.vtkPolyDataMapper()
    station_mapper.SetInputConnection(glyph.GetOutputPort())
    station_mapper.SetLookupTable(lut)
    station_mapper.SetScalarRange(temp_min, temp_max)
    
    station_actor = vtk.vtkActor()
    station_actor.SetMapper(station_mapper)
    station_actor.GetProperty().SetAmbient(0.4)
    station_actor.GetProperty().SetEdgeVisibility(True)
    station_actor.GetProperty().SetEdgeColor(0.2, 0.2, 0.2)
    
    # --- Scalar Bar ---
    scalar_bar = create_scalar_bar(lut)
    
    # --- Renderer Setup ---
    renderer = vtk.vtkRenderer()
    renderer.SetBackground(0.92, 0.92, 0.95)
    renderer.AddActor(surface_actor)
    renderer.AddActor(station_actor)
    renderer.AddActor2D(scalar_bar)
    
    render_window = vtk.vtkRenderWindow()
    render_window.AddRenderer(renderer)
    render_window.SetSize(1400, 900)
    render_window.SetOffScreenRendering(1)
    
    # Set up camera for 2D map view
    camera = renderer.GetActiveCamera()
    camera.SetPosition(-95, 37, 100)
    camera.SetFocalPoint(-95, 37, 0)
    camera.SetViewUp(0, 1, 0)
    camera.ParallelProjectionOn()
    camera.SetParallelScale(22)
    renderer.ResetCamera()
    
    # --- Trame Server ---
    server = get_server(client_type="vue3")
    state, ctrl = server.state, server.controller
    
    # Initial state
    state.time_index = 0
    state.time_label = time_labels[0] if time_labels else ""
    state.show_stations = True
    state.trame__title = "NOAA Weather Forecast"
    
    # --- State Change Handlers ---
    @state.change("time_index")
    def on_time_change(time_index, **kwargs):
        if 0 <= time_index < len(time_steps):
            state.time_label = time_labels[time_index]
            
            # Get new data
            points = get_temperatures_at_time(weather_data, time_steps[time_index])
            
            # Update surface
            new_surface_pd = build_surface_polydata(points)
            delaunay.SetInputData(new_surface_pd)
            delaunay.Update()
            
            # Update stations
            new_station_pd = build_station_polydata(points)
            glyph.SetInputData(new_station_pd)
            glyph.Update()
            
            ctrl.view_update()
    
    @state.change("show_stations")
    def on_show_stations(show_stations, **kwargs):
        station_actor.SetVisibility(show_stations)
        ctrl.view_update()
    
    # --- Build UI ---
    with SinglePageLayout(server) as layout:
        layout.title.set_text("NOAA Weather Forecast")
        layout.icon.click = ctrl.view_reset_camera
        
        with layout.toolbar:
            v3.VSpacer()
            
            # Time display chip
            v3.VChip(
                variant="elevated",
                color="primary",
                class_="mr-4",
            ).add_child("{{ time_label }}")
            
            # Show/hide stations toggle
            v3.VSwitch(
                v_model=("show_stations",),
                label="Show Stations",
                hide_details=True,
                density="compact",
                class_="mr-4",
                color="primary"
            )
        
        with layout.content:
            with v3.VContainer(fluid=True, classes="fill-height pa-0"):
                view = vtk_widgets.VtkLocalView(
                    render_window,
                    ref="view",
                    style="width: 100%; height: 100%;"
                )
                ctrl.view_update = view.update
                ctrl.view_reset_camera = view.reset_camera
        
        with layout.footer:
            with v3.VContainer(fluid=True, class_="pa-2"):
                v3.VSlider(
                    v_model=("time_index",),
                    min=0,
                    max=len(time_steps) - 1,
                    step=1,
                    label="Forecast Time",
                    hide_details=True,
                    thumb_label=True,
                    color="primary",
                    track_color="grey"
                )
    
    return server


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="NOAA Weather Visualization")
    parser.add_argument(
        "--data", 
        type=str, 
        default="national_weather.json",
        help="Path to weather data JSON file"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Server port"
    )
    args = parser.parse_args()
    
    server = create_app(args.data)
    server.start(port=args.port)


if __name__ == "__main__":
    main()