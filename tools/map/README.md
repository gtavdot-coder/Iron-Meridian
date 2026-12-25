# The map

`map/world.webp` is the whole world. `map/1_x_y.webp` and `map/2_x_y.webp` are sharper squares that load as you zoom in.
Province outlines (`shapes`), the list of sharp squares (`tiles`), sea lanes and opened straits are in the map data in `index.html`.

To rebuild, copy this folder outside the repository, put Natural Earth's 10m countries, rivers and lakes GeoJSON files beside it, and run in order:
`dl.py ter`, `dl.py cov`, `s2dl.py` (lists the pictures), `s2dl.py 0` to `s2dl.py 3` (about 6 minutes side by side), `step1.py`, `step2.py`, `labels.py`, `shapes.py`, `tiles.py`. Change the paths at the top of the files to match your folders.
`paint.py` holds the colours. The land is the Sentinel-2 satellite picture with haze and glare taken out, plus relief shading and depth-coloured sea.
`names.py path/to/index.html` rewrites the names of seas, mountains, deserts, rivers, lakes and peaks; it needs Natural Earth's marine polygons, region polygons and elevation points as well.
`sealanes.py` runs from the repository root and rewrites the lanes in `index.html`.
Run `portlanes.mjs` after it: it adds a lane to every port that has none and joins crossing lanes. Ships can only sail on lanes.
Then run `offshore.py`: it takes lanes that touch land off it. Raise LANEV in `index.html` after any lane change, so ships in running wars move over.

When the pictures change, raise `MAPV` in `index.html` and the same number in `sw.js`, so players get the new ones.

Sources: © ESA WorldCover project 2021, contains modified Copernicus Sentinel data (CC BY 4.0), land cover and Sentinel-2 yearly composite; Terrain Tiles on AWS (USGS, NOAA and others); Natural Earth.

## Roads and water

Roads keep off lakes and the sea, and `fords` in the map data lists where each road crosses a river: road number, then distances along it.
After `tools/make_roads.py`, copy `reroute.cpp` and `dryroads1.py` to `dryroads3.py` outside the repository with Natural Earth's 10m land, minor islands, lakes and
rivers GeoJSON files, build `g++ -O3 -std=c++17 reroute.cpp -o re`, and run `dryroads1.py`, `dryroads2.py` and `dryroads3.py 6 write` (6 is the smallest river rank used).
Change the paths at the top of the files to match your folders. Raise ROADV in `index.html` after any road change, so troops in running wars take the new roads.
