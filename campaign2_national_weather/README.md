# Campaign 2: National Weather

A Trame app showing NOAA forecast temperatures across the United States as an interpolated
color surface (VTK Delaunay triangulation), with station markers and a forecast-time slider.

## Files

| File | Purpose |
|------|---------|
| `app.py` | Trame + VTK app (`VtkLocalView`) |
| `fetch_national_weather.py` | Samples a grid of US locations from the NWS API (api.weather.gov) and writes the dataset |
| `fetch_point_forecast.py` | Minimal example of the NWS API: lat/lon → grid point → forecast |
| `national_weather.json` | The dataset used in the thesis (committed, so the app runs without fetching) |

## Running

```bash
python campaign2_national_weather/app.py                       # uses national_weather.json
python campaign2_national_weather/app.py --data other.json --port 8081
```

To fetch fresh data, set a contact address (the NWS API requires one in the User-Agent):

```bash
NWS_CONTACT=you@example.com python campaign2_national_weather/fetch_national_weather.py
```
