
# Interactive Level Tagging
#
# On-demand tool: draw first, then run the script to tag objects with a level
# name and elevation. The values are stored as Attribute User Text named
# "Level" and "Elevation".
#
# Open the ScriptEditor in Rhino and create a new Python script.
# Paste this file, then click the Play button.


import rhinoscriptsyntax as rs

def tag_levels_interactively():
    # 1. Ask the user to select the objects
    objs = rs.GetObjects("Select objects to assign to a Level", preselect=True)
    if not objs:
        print("No objects selected. Script cancelled.")
        return

    # 2. Ask for the Level Name (default is GF)
    level_name = rs.GetString("Enter Level Name (e.g., GF, 01, 02, 03)", "GF")
    if not level_name: return
    
    # 3. Ask for the Elevation (default is 0)
    elevation = rs.GetString("Enter Elevation in mm (e.g., 0, 3150, 6300)", "0")
    if not elevation: return

    # 4. Apply the User Text to every selected object
    for obj in objs:
        rs.SetUserText(obj, "Level", level_name)
        rs.SetUserText(obj, "Elevation", elevation)
        
    # 5. Print confirmation to the command line
    print("Success! Tagged {} object(s) as Level '{}' at Elevation {}mm.".format(len(objs), level_name, elevation))

# Run the function
tag_levels_interactively()




# How to test it

# In your Rhino model, draw a few closed polylines. Make sure they are on the A-WALL-EXT layer.
# Select those polylines.
# Run the script.
# Look at the Rhino command line (or the output panel of the Script Editor). It will say: Select objects to assign to a Level. (Since you already selected them, press Enter to confirm the selection).
# It will prompt: Enter Level Name (e.g., GF, 01, 02, 03) <GF>.
# Type GF and hit Enter.
# It will prompt: Enter Elevation in mm (e.g., 0, 3150, 6300) <0>.
# Type 0 and hit Enter.
# The script will print: Success! Tagged 3 object(s) as Level 'GF'...
# How to verify it worked:
# Click on one of the walls you just tagged.
# Open the Properties panel (F3).
# Scroll down to Attribute User Text.
# You will see Level | GF and Elevation | 0 listed there.


# How to turn the script into a Custom Command

# Save the tagging script you just ran to your computer as a Python file.
# Open Notepad (or your preferred text editor).
# Paste the tagging code.
# Save it as TagLevel.py somewhere safe (e.g., C:\RhinoScripts\TagLevel.py).
# Go back to Rhino. Type Options in the command line.
# Go to the Aliases tab on the left.
# Click New.
# In the "Alias" box, type: TagLevel (or whatever you want to type in the command line).
# In the "Command macro" box, paste this exact line (change the file path to wherever you saved the file):
# ! _-RunPythonScript "C:\RhinoScripts\TagLevel.py"
# Click OK.

# Now, how to use it:
# Draw your walls -> Select them -> Type TagLevel in the command line -> Hit Enter -> The prompts will pop up just like a normal Rhino command!

# Note that the Rhino command line defaults to running external .py files in Python 2 (IronPython) for now!!