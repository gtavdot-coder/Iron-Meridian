# Unit pictures

`models.js` holds a small 3D model of every unit and missile. `units.webp` in the site root is the finished sheet.

To rebuild it, in a copy of this folder outside the repository:

    npm i three@0.170 esbuild playwright
    PW=$PWD/node_modules/playwright node shoot.mjs sheet /path/to/repo/units.webp

If the printed order changes, update the `ARO` list in `index.html` to match.
