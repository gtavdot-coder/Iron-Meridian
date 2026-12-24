# The map

`map/world.webp` is the whole world. `map/1_x_y.webp` and `map/2_x_y.webp` are sharper squares that load as you zoom in.
Province outlines (`shapes`), the list of sharp squares (`tiles`), sea lanes and opened straits are in the map data in `index.html`.

To rebuild, copy this folder outside the repository, put Natural Earth's 10m countries, rivers and lakes GeoJSON files beside it, and run in order:
`dl.py ter`, `dl.py cov`, `step1.py`, `labels.py`, `shapes.py`, `tiles.py`. Change the paths at the top of the files to match your folders.
`paint.py` holds the colours, and also needs a small satellite picture of the world for broad colour (`tex.jpg`; the one in use is in the history of `index.html`).
`sealanes.py` runs from the repository root and rewrites the lanes in `index.html`.

When the pictures change, raise `MAPV` in `index.html` and the same number in `sw.js`, so players get the new ones.

Sources: © ESA WorldCover project 2021, contains modified Copernicus Sentinel data (CC BY 4.0); Terrain Tiles on AWS (USGS, NOAA and others); Natural Earth.
