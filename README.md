# EDL Utilities

## Pyramix XML → Reaper Multitrack

```
1. Set edit cursor in Reaper
2. Run apply_pyramix_xml_to_multitrack.lua
3. Enter path to XML file
```

Creates edited multitrack at cursor from Pyramix edits.

## Other Tools

Samplitude EDL → OTIO:
```bash
python3.9 edl2otio.py --infile file.edl --track 1 --fps 25
```

Samplitude EDL → CSV:
```bash
python3.9 edl2csv.py --infile file.edl --track 1 --fps 25
```

Reaper region → OTIO:
```bash
/Applications/REAPER.app/Contents/MacOS/REAPER "project.rpp" "region_to_otio.lua" -close:nosave:exit
```
Edit `region_to_otio.lua` to set region name and render options.
