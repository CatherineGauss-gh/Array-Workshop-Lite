# Array Workshop Lite

Edit copies of a mesh in a Blender Array. Hide selected positions while the modifier stays editable, or turn the visible copies into separate objects.

## Install

1. Open Edit > Preferences > Add-ons and choose Install from Disk in the top-right menu.
2. Select the ZIP as downloaded. Enable Array Workshop Lite if needed.
3. In Object Mode, select a mesh with an Array modifier. In the 3D Viewport press N and open Array Workshop Lite. Use Settings to choose a modifier if the object has several arrays.

The sidebar tab can be renamed in the extension preferences. Clear the name to restore the default. Blender 4.2 or newer is required. The extension uses only Blender's bundled Python libraries and works offline.

## Exclude

Each copy has a position, starting at 1. Excluding a copy leaves a gap. The other positions keep their numbers, even after you change Count or the spacing.

- Click Pick to Exclude, then click copies in the viewport. Click again to toggle a position. Shift-click selects a range from your last click. Ctrl+Z undoes a pick. Enter confirms and Esc cancels.
- To use numbers, enter a list or range such as `2, 4-6` in Numbers. Click Exclude.
- Click Restore to bring back the listed positions. With Numbers empty, click Restore and pick the red previews. Restore All clears all exclusions on the active Array, including any beyond the current Count.
- The picker works on the last visible Array. To edit an earlier Array use Numbers.

Exclusions are stored in the scene as Geometry Nodes modifiers. Leave the AT helper modifiers next to their Array. Restore All removes those helpers. If the Array was deleted by hand, use Clean Up Orphan Helpers on that object.

## Split Array

Split uses the visible positions and keeps the original local pivot of each copy. Disconnected mesh parts of one copy stay together.

- **Independent** gives each result its own mesh.
- **Linked** shares a mesh between the results. Edit the geometry of one object to change all linked copies. You can move the objects independently in either mode.
- Enable **Keep Original** in Settings before splitting to hide a backup of the editable array in the active view layer and in renders. Restore its eye and camera switches in the Outliner. The backup is independent of the new linked mesh. With Keep Original off the original object becomes the first visible result.
- Enable **Custom Names** and try `Mochi_##` with Start set to 1. Results are numbered consecutively across visible positions. Use `{name}` for the source name and one group of # signs for the number.
- Use Ctrl+Z to undo the last operation.

## Practice

In the optional practice scene open the file with Load UI enabled. The upper rows are examples. Select the lower rows for practice.

1. Select **01 Mochi**. In Exclude enter `3, 8` and click Exclude. Try Restore All and repeat with the picker.
2. Select **02 Mochi**. In Settings enable Keep Original and Custom Names. Enter `Mochi_##` and set Start to 1. Open Split Array and click Independent. Deselect the results, select the even-numbered objects and move them up along Z. Undo and try Linked to compare mesh editing.

## Compatibility

Use a local static mesh with a standard Array modifier. Blender 5 also supports the built-in node-based Array. Turn off Merge and remove end caps. Split needs zero legacy UV offsets. If a modifier stack would change the result, the panel explains what to check. Save before large operations.

The extension ID is `array_workshop_lite`. The basic exclusion format is shared with Array Workshop. Objects with additional array effects or saved model and surface settings are protected from editing here.

## License

GPL-3.0-or-later. The ZIP includes the Python source and the license text in LICENSE.
