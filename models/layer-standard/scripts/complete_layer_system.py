# Complete Layer System
#
# Builds the layer table in Rhino: 66 layers across General, Architecture and
# Structure, with print widths, linetypes and screen colours.
#
# 1. Open Rhino.
# 2. Type ScriptEditor in the command line.
# 3. Create a new Python script.
# 4. Paste this file, then click the Play button.



import rhinoscriptsyntax as rs
import scriptcontext as sc

def build_complete_template():
    # Pen weights in mm, following the ISO 128 line-weight series
    PENS = {
        "A": 0.50,  # Heavy cut: walls, slabs, columns
        "B": 0.35,  # Major: int walls, stairs
        "C": 0.25,  # Medium: furniture, ceilings
        "D": 0.18,  # Light: dims, text, hidden
        "E": 0.13   # Fine: hatches, swings, guides
    }

    # LAYER DEFINITIONS: (Name, Pen Code, Linetype, Screen Color)
    # If Linetype doesn't exist, it will fall back to Continuous.
    layers = [
        # --- G: GENERAL & ANNOTATION ---
        # Screen colours for development layers
        ("G-DEVL-GUID", "E", "Continuous", (255, 0, 255)),   # Magenta
        ("G-DEVL-BNDY", "B", "DashDot", (255, 0, 0)),        # Red
        ("G-DEVL-MASS", "B", "Continuous", (150, 150, 150)), # Grey
        # Everything else in G is White (Black on screen)
        ("G-ANNO-TTLB", "C", "Continuous", (0, 0, 0)),
        ("G-ANNO-GRID", "C", "Continuous", (0, 0, 0)),
        ("G-ANNO-SECT", "B", "Continuous", (0, 0, 0)),
        ("G-ANNO-TEXT", "D", "Continuous", (0, 0, 0)),
        ("G-ANNO-DIMS", "D", "Continuous", (0, 0, 0)),
        ("G-ANNO-LEGN", "D", "Continuous", (0, 0, 0)),
        ("G-ANNO-TABL", "D", "Continuous", (0, 0, 0)),
        ("G-ANNO-SYMB", "D", "Continuous", (0, 0, 0)),
        ("G-ANNO-REVS", "C", "Continuous", (0, 0, 0)),
        ("G-ANNO-MATC", "C", "Hidden", (0, 0, 0)),
        ("G-DEVL-SKET", "E", "Continuous", (0, 0, 0)),
        ("G-DEVL-GHIS", "E", "Continuous", (0, 0, 0)),
        ("G-DEVL-ENVL", "B", "Continuous", (0, 0, 0)),
        ("G-DEVL-FOOT", "B", "Continuous", (0, 0, 0)),
        ("G-OPTN-VOL1", "E", "Continuous", (0, 0, 0)),
        ("G-OPTN-FAC1", "E", "Continuous", (0, 0, 0)),
        ("G-BLKB", "E", "Continuous", (0, 0, 0)),

        # --- A: ARCHITECTURE ---
        ("A-SITE-CONT", "D", "Continuous", (255, 255, 255)),
        ("A-SITE-BNDY", "B", "DashDot", (255, 0, 0)),
        ("A-SITE-ROAD", "C", "Continuous", (255, 255, 255)),
        ("A-SITE-HARD", "C", "Continuous", (173, 216, 230)), # Light Blue
        ("A-SITE-PARK", "D", "Continuous", (255, 255, 255)),
        ("A-SITE-PLNT", "D", "Continuous", (34, 139, 34)),   # Forest Green
        ("A-SITE-UTIL", "D", "DashDot", (255, 255, 255)),
        ("A-SITE-BLDG", "C", "Continuous", (255, 255, 255)),
        ("A-GRID", "D", "Center", (255, 255, 0)),            # Yellow
        
        ("A-WALL-EXT", "A", "Continuous", (255, 140, 0)),    # Orange
        ("A-WALL-INT", "B", "Continuous", (220, 20, 60)),    # Crimson
        ("A-WALL-HIDD", "D", "Hidden", (255, 255, 255)),
        ("A-WALL-ABOV", "D", "Hidden", (255, 255, 255)),
        
        ("A-GLAZ", "D", "Continuous", (0, 255, 255)),        # Cyan
        ("A-DOOR", "B", "Continuous", (100, 149, 237)),      # Blue
        ("A-DOOR-SWNG", "E", "Continuous", (100, 149, 237)), # Blue
        ("A-WIND", "B", "Continuous", (0, 255, 255)),        # Cyan
        ("A-WIND-SWNG", "E", "Continuous", (0, 255, 255)),   # Cyan
        
        ("A-FLOR-SLAB", "A", "Continuous", (139, 69, 19)),   # Brown
        ("A-FLOR-FIN", "C", "Continuous", (210, 180, 140)),  # Tan
        ("A-FLOR-ABOV", "D", "Hidden", (255, 255, 255)),
        ("A-CLNG", "C", "Continuous", (173, 216, 230)),      # Light Blue
        
        ("A-ROOF-SLAB", "A", "Continuous", (255, 140, 0)),   # Orange
        ("A-ROOF", "C", "Continuous", (255, 255, 255)),
        
        ("A-STRS", "B", "Continuous", (255, 215, 0)),        # Gold
        ("A-STRS-ABOV", "D", "Hidden", (255, 255, 255)),
        ("A-RAMP", "B", "Continuous", (255, 255, 255)),
        ("A-LIFT", "B", "Continuous", (255, 255, 255)),
        ("A-RAIL", "C", "Continuous", (255, 255, 255)),
        
        ("A-FURN-FREE", "C", "Continuous", (138, 43, 226)),  # Purple
        ("A-FURN-FIXE", "B", "Continuous", (75, 0, 130)),    # Indigo
        ("A-FIXT", "C", "Continuous", (255, 255, 255)),
        ("A-EGRS", "C", "Continuous", (255, 255, 255)),
        ("A-ENTO", "E", "Continuous", (150, 150, 150)),
        ("A-AREA", "E", "Continuous", (255, 255, 255)),
        
        ("A-PATT-EBLK", "E", "Continuous", (255, 140, 0)),
        ("A-PATT-IBLK", "E", "Continuous", (255, 140, 0)),
        ("A-PATT-CONC", "E", "Continuous", (255, 140, 0)),
        ("A-PATT-TILE", "E", "Continuous", (255, 255, 255)),
        ("A-PATT-WOOD", "E", "Continuous", (255, 255, 255)),
        ("A-PATT-ROOF", "E", "Continuous", (255, 255, 255)),

        # --- S: STRUCTURE ---
        ("S-COLS", "A", "Continuous", (255, 140, 0)),        # Orange
        ("S-COLS-HIDD", "D", "Hidden", (255, 140, 0)),
        ("S-BEAM", "D", "Hidden", (255, 140, 0)),
        ("S-FNDN", "D", "Hidden", (255, 140, 0)),
        ("S-CORE", "B", "Continuous", (255, 140, 0))
    ]

    # Check available linetypes to prevent errors
    available_linetypes = [lt.Name for lt in sc.doc.Linetypes]

    for name, pen_code, ltype, color in layers:
        # 1. Create Layer if it doesn't exist
        if not rs.IsLayer(name): 
            rs.AddLayer(name)
            
        # 2. Set Print Width (Line Weight)
        rs.LayerPrintWidth(name, PENS[pen_code])
        
        # 3. Set Linetype (with fallback to Continuous)
        if ltype in available_linetypes or ltype == "Continuous":
            rs.LayerLinetype(name, ltype)
        else:
            rs.LayerLinetype(name, "Continuous")
            
        # 4. Set Screen Color (Presentation Flair)
        rs.LayerColor(name, color)
        
        # 5. Set Print Color to BLACK (Professional Output)
        rs.LayerPrintColor(name, (0,0,0))

    print("All layers built successfully. Colors applied for screen, Black enforced for print.")

# Run the function
build_complete_template()





#What to check after running:

# Open your Layers Panel (F3). You will see all 66 layers.
# The A-, S-, and A-SITE- layers will have your colors.
# The G- layers will be white (except the 3 you specified).
# The Print Width column will show the pen weights (0.50, 0.35, 0.25, 0.18, 0.13).
# If you click on any layer and look at the Print Color swatch at the bottom of the Layers panel, it will be pure Black.