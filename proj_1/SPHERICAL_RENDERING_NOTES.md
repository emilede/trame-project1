# Spherical Rendering Investigation

## The Problem

Your mantle convection data is naturally in spherical coordinates (latitude, longitude, radius), but we've only been able to render it as a Cartesian box. Why?

## VTK Data Types & Mappers Compatibility

### Option 1: vtkImageData (Cartesian - What Works Now)
```
Data Type: vtkImageData
✓ Works with: vtkOpenGLGPUVolumeRayCastMapper (GPU accelerated)
✓ Works with: vtkSmartVolumeMapper
✗ Problem: Treats data as rectangular grid, not spherical
```
**Result:** Fast, but geometrically incorrect (Earth looks like a box)

### Option 2: vtkStructuredGrid (Spherical - What We Want)
```
Data Type: vtkStructuredGrid (arbitrary point positions)
✓ Works with: vtkDataSetMapper (CPU only)
✓ Works with: vtkPolyDataMapper (via surface extraction)
✗ Does NOT work with: vtkOpenGLGPUVolumeRayCastMapper
✗ Does NOT work with: Most volume rendering mappers
```
**Result:** Correct geometry, but limited rendering options

## Why Volume Rendering Fails with Spherical Data

**Volume rendering requires regular grids** for ray-marching algorithms to work efficiently:
- GPU volume mappers need evenly-spaced voxels in 3D
- They trace rays through the volume using predictable grid steps
- Spherical coordinates create irregular spacing in Cartesian space

**The error you saw:**
```
vtkOpenGLGPUVolumeRayCastMapper requires vtkImageData or vtkRectilinearGrid
```

This is a **VTK limitation**, not Trame, not your code.

## Possible Solutions

### Solution A: Surface Rendering (Test in test_spherical.py)
```python
# Use vtkDataSetMapper to render the structured grid
mapper = vtkDataSetMapper()
mapper.SetInputData(spherical_grid)
actor = vtkActor()
```
**Pros:**
- Correct spherical geometry
- Works with vtkStructuredGrid

**Cons:**
- Renders surfaces, not volumes (less visual depth)
- CPU-based (slower)
- May be noisy with large datasets

### Solution B: Resampling to Regular Grid
```python
# Use vtkProbeFilter to resample spherical data onto Cartesian grid
# This creates a proper spherical shell in vtkImageData
probe = vtkProbeFilter()
probe.SetSourceData(spherical_grid)
probe.SetInputData(cartesian_grid)  # Regular grid you create
```
**Pros:**
- Can use GPU volume rendering
- Correct spherical geometry

**Cons:**
- Requires interpolation (may lose detail)
- More complex to set up
- Need to create target grid

### Solution C: GPU Mesh Rendering with vtkPolyDataMapper
```python
# Extract outer surface and render as mesh
surface = vtkDataSetSurfaceFilter()
surface.SetInputData(spherical_grid)
mapper = vtkPolyDataMapper()
mapper.SetInputConnection(surface.GetOutputPort())
```
**Pros:**
- GPU accelerated
- Correct geometry
- Good for showing boundaries

**Cons:**
- Only shows surface, not interior
- Not true volume rendering

### Solution D: Accept Cartesian (Current Approach)
Keep using vtkImageData for speed, acknowledge geometric distortion.

**Pros:**
- Fast GPU rendering
- Simple code
- Good for prototyping

**Cons:**
- Geometrically incorrect
- Earth looks like a box

## Testing Strategy

1. **Run test_spherical.py** - Tests basic spherical rendering with vtkDataSetMapper
   - If this works: Problem is mapper compatibility
   - If this fails: Problem is coordinate transformation or data

2. **Check Performance** - Does surface rendering perform well enough?

3. **Decide on tradeoff:**
   - Need speed? → Stick with Cartesian
   - Need accuracy? → Use surface rendering
   - Need both? → Implement resampling

## Key Questions to Answer

1. **Does test_spherical.py render anything?**
   - YES → VTK can handle spherical data, just not with volume rendering
   - NO → Issue with coordinate transformation or memory

2. **Is the performance acceptable?**
   - vtkDataSetMapper is CPU-based and slower
   - Large datasets (13M points) might be sluggish

3. **Do you need true volume rendering?**
   - If showing interior structure is critical → Consider resampling
   - If surface visualization is sufficient → Surface rendering works

## Why This is Confusing

The error message isn't clear:
- "SetInput requires vtkImageData" sounds like a Trame issue
- Actually it's **VTK's volume rendering limitation**
- **Not your fault** - this is a known VTK constraint

Volume rendering + arbitrary geometry = Hard problem in computer graphics!
