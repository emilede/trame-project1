
# Data files are looked up next to this script; switch there so it runs from any directory.
import os as _os
_os.chdir(_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)))))

import geopandas as gpd
from vtkmodules.vtkCommonCore import vtkPoints
from vtk import vtkFloatArray, vtkVertexGlyphFilter, vtkPolyData, vtkPolyDataMapper, vtkActor, vtkRenderer, vtkRenderWindow, vtkRenderWindowInteractor, vtkCellArray, vtkPolyLine
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleSwitch #noqa
import vtkmodules.vtkRenderingOpenGL2 #noqa

from trame.app import get_server
from trame.ui.vuetify import SinglePageLayout
from trame.widgets import vtk as vtk_widgets

coastlines = gpd.read_file('coastlines-split-4326/lines.shp')
coastlines['geometry'] = coastlines['geometry'].simplify(tolerance=0.1)

coast_pts = vtkPoints()
coast_lines = vtkCellArray()

points_idx = 0

for index, row in coastlines.iterrows():
    geometry = row['geometry']
    num_points = len(geometry.coords)
    
    # Create polyline for THIS coastline
    cur_polyline = vtkPolyLine()
    cur_polyline.GetPointIds().SetNumberOfIds(num_points)
    
    # Add points and set IDs
    for i, coord in enumerate(geometry.coords):
        lon, lat = coord
        coast_pts.InsertNextPoint(lon, lat, 0)
        cur_polyline.GetPointIds().SetId(i, points_idx + i)
    
    # Add this polyline to the cell array
    coast_lines.InsertNextCell(cur_polyline)

    # Move index forward for next coastline
    points_idx += num_points

coast_poly = vtkPolyData()
coast_poly.SetPoints(coast_pts)
coast_poly.SetLines(coast_lines)

coast_mapper = vtkPolyDataMapper()
coast_mapper.SetInputData(coast_poly)

coast_actor = vtkActor()
coast_actor.SetMapper(coast_mapper)

coast_renderer = vtkRenderer()
coast_renderer.AddActor(coast_actor)

    




