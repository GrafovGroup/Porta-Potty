# Maple Door artwork

Option 01 is the approved identity for the English and French site. The other four options remain in the design archive.

[Comparison sheet](logo-options.png) · [Interactive review on the local server](http://127.0.0.1:8797/__logos/)

All lettering is outlined. The SVGs work at print size, in a browser or in a vector editor. Download the normal version for light surfaces and the reverse version for dark surfaces. The icon is a square symbol for the browser tab. The reversible header, footer, icon files and manifest paths are shared across languages.

| Selection | Direction | Typeface used for outlines |
| --- | --- | --- |
| [01-maple-door](options/01-maple-door/ink.svg) | Canadian maple leaf on a portable toilet door, with the original green and orange | Inter 830 |
| [02-double-p](options/02-double-p/ink.svg) | Geometric double P and a lowercase wordmark | Outfit 770 |
| [03-express](options/03-express/ink.svg) | Delivery stripes, angled cabin and all-cap lettering | Barlow Condensed ExtraBold Italic |
| [04-coast](options/04-coast/ink.svg) | Mountain, sunrise and water emblem with a serif wordmark | Fraunces 790 |
| [05-fresh](options/05-fresh/ink.svg) | Water drop, sparkle and rounded lettering | Nunito 960 |

## Editing

Change the name in [selection.txt](selection.txt) to switch the build. Each option has six self-contained files. Keep the same 510 × 100 and 100 × 100 SVG view boxes for consistent sizing. After editing an icon, use the optional `python3 brand/icons.py` from the website folder with Playwright and installed Chrome to regenerate the multi-resolution ICO and 180 and 512 pixel launcher PNG files. Normal builds use existing assets and require no design dependencies.

[draw.py](draw.py) is optional source for the drawn symbols and lettering. Running it overwrites all five sets of SVGs. Save hand edits first. It uses FontTools, Brotli, uharfbuzz and the site's local Inter font. For the other lettering sources, put these open font files in a temporary folder under the listed names, then run `python3 brand/draw.py /path/to/fonts`. These tools and original font files are unnecessary for display.

* [Outfit](https://github.com/google/fonts/tree/main/ofl/outfit) variable weight as `outfit.ttf`
* [Barlow Condensed](https://github.com/google/fonts/tree/main/ofl/barlowcondensed) ExtraBold Italic as `barlowcondensed.ttf`
* [Fraunces](https://github.com/google/fonts/tree/main/ofl/fraunces) upright variable as `fraunces.ttf`
* [Nunito](https://github.com/google/fonts/tree/main/ofl/nunito) upright variable as `nunito.ttf`
