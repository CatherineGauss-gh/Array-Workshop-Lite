<p align="center"><a href="README.md" lang="en">English</a> &nbsp; / &nbsp; <a href="README_RU.md" lang="ru">Русский</a></p>

<p align="center"><img src="assets/cover.png" width="100%" alt="Array Workshop Lite"></p>

<p align="center">
  <img src="assets/blender.svg" alt="Blender 4.2+">
  <a href="CHANGELOG.md"><img src="assets/version.svg" alt="Version 1.0.0"></a>
  <a href="LICENSE"><img src="assets/license.svg" alt="License GPL-3.0-or-later"></a>
  <a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases/latest/download/ArrayWorkshopLite.zip"><img src="assets/free.svg" alt="Free Download"></a>
</p>

<p align="center"><a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases/latest/download/ArrayWorkshopLite.zip"><img src="assets/download-en.svg" alt="Download Array Workshop Lite" width="374"></a></p>

<p align="center">
  <a href="#practice">Documentation</a> &nbsp; · &nbsp;
  <a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/raw/main/examples/ArrayWorkshopLite.blend">Practice Scene</a> &nbsp; · &nbsp;
  <a href="https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues/new?template=bug_report.yml">Report a Bug</a> &nbsp; · &nbsp;
  <a href="README_RU.md">Русская версия</a>
</p>

# Array Workshop Lite

Array Workshop Lite is a free Blender add-on for working with individual copies in an Array modifier. Leave a gap in a railing while you adjust the spacing, then turn the remaining sections into objects you can rotate around their own origins.

## Exclude

Hide selected copies without applying the modifier. A missing fence board, a break in a row of pillars or an empty shelf slot stays in the same numbered position as you edit the layout.

- Click **Pick to Exclude** and select copies in the 3D Viewport. Click again to toggle a copy. Shift-click the last copy to select a range from your previous click.
- Press **Enter** to confirm or **Esc** to cancel. **Ctrl+Z** undoes a pick.
- To work by number, enter a list or range such as `2, 4-6` in **Numbers** and click **Exclude**. Counting starts at 1.
- Use **Restore** for specific positions or **Restore All** for the active array. The remaining copies keep their numbers when you change **Count** or spacing.

![Pick copies 3 and 8, confirm the gaps, then restore the row](assets/exclude.gif)

## Split Array

Create one object per visible copy. Each keeps its local origin, even when its mesh has several disconnected parts. Excluded copies are skipped. A row of ten with two exclusions produces eight objects.

- **Independent** gives each object its own mesh. Edit one board to chip its edge without affecting the others.
- **Linked** shares a mesh across the results. Edit the shape once to update every linked board. Each object still has its own position, rotation and scale.

![Split ten copies into independently editable objects and move every second object up along Z](assets/split-array.gif)

### Keep Original

Enable **Settings → Keep Original** before splitting to keep a hidden backup with its editable Array modifier. Turn the eye and camera icons back on in the Outliner to restore the original in the viewport and in renders. With this option off, the source becomes the first visible result.

### Custom Names

Enable **Custom Names** in **Settings**, choose a **Pattern** and set **Start**. The visible results are numbered consecutively. Use one group of `#` signs for the number and `{name}` for the source name.

| Pattern | Start | First three objects |
| :--- | :---: | :--- |
| `Fence_##` | 1 | `Fence_01`, `Fence_02`, `Fence_03` |

## Installation

> [!IMPORTANT]
> Download **[ArrayWorkshopLite.zip](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases/latest/download/ArrayWorkshopLite.zip)** from the **Assets** section of [Releases](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/releases). The automatic **Source code** archives and **Code → Download ZIP** contain the repository and cannot be installed directly as this extension.

1. Download the installer above and leave the ZIP intact.
2. Open Blender 4.2 or newer.
3. Go to **Edit → Preferences → Add-ons**.
4. Open the menu at the top right and choose **Install from Disk**.
5. Select `ArrayWorkshopLite.zip` and confirm the installation.
6. Enable **Array Workshop Lite** if needed.
7. In **Object Mode**, select a mesh with an Array modifier. Move the pointer over the 3D Viewport, press **N** and open the **Array Workshop Lite** tab.

If the mesh has several arrays, choose the one to edit in **Settings**.

<a name="practice"></a>

## Documentation & Practice Files

[English PDF Guide](docs/ArrayWorkshopLite-Guide-EN.pdf) · [Russian PDF Guide](docs/ArrayWorkshopLite-Guide-RU.pdf) · [Blender Practice Scene](examples/ArrayWorkshopLite.blend) · [Download .blend](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/raw/main/examples/ArrayWorkshopLite.blend)

The included guides cover the full version of Array Workshop. Features available in the Lite edition are marked with green **LITE** badges.

Open `ArrayWorkshopLite.blend` with **Load UI** enabled. The upper **Example** rows show the finished results. Use the editable objects in the lower **Practice** rows.

| Exercise | Try it in the scene | Guide |
| :--- | :--- | :---: |
| **01 Exclude** | Select **01 Mochi**, enter `3, 8` in **Numbers** and click **Exclude**. Try **Restore All**, then repeat with the picker. | p. 5 |
| **02 Split Array** | Select **02 Mochi**. Enable **Keep Original** and **Custom Names**, set `Mochi_##` and start at 1. Choose **Independent**, then move every second object up along Z. Undo and compare with **Linked**. | pp. 1, 6 |

## Lite and Full

| Feature | Lite | Full |
| :--- | :---: | :---: |
| Split Array | ✓ | ✓ |
| Independent Objects | ✓ | ✓ |
| Linked Objects | ✓ | ✓ |
| Keep Original | ✓ | ✓ |
| Custom Names | ✓ | ✓ |
| Exclude | ✓ | ✓ |
| Interactive Picking for Exclude | ✓ | ✓ |
| Extract | - | ✓ |
| Replace | - | ✓ |
| 2D / 3D Array | - | ✓ |
| Group Array | - | ✓ |
| Fit to Plane | - | ✓ |
| Hexagon and Brick Patterns | - | ✓ |
| Array Along Curve | - | ✓ |
| Model Variations | - | ✓ |
| Material Variations | - | ✓ |
| UV Variations | - | ✓ |

### Full Version

Looking for more ways to work with arrays? Array Workshop Full can fit rows to a plane, follow a curve or swap individual models. It also lets you vary materials and UVs across the array.

[![Get the Full Version](assets/full-en.svg)](https://boosty.to/catherinegauss/posts/3b01d80f-053a-4a8c-9887-d7b1d00f0323?share=post_link)

## Compatibility

- **Blender 4.2+** with the legacy Array modifier. Blender 5.x also supports the built-in node-based Array.
- Works offline with Blender's bundled Python libraries. No external dependencies.

### Known Limitations

- Use a local, static mesh. Disable **Merge** and remove end caps. For **Split Array**, set both legacy UV offsets to zero.
- The viewport picker works on the last visible Array in the stack. For earlier arrays, use **Numbers**.
- Exclusions use Geometry Nodes helpers. Keep the **AT** modifiers next to their Array. **Restore All** clears the helpers. If you removed an Array manually, use **Clean Up Orphan Helpers**.
- Lite protects objects that carry extra array effects or saved model and surface settings from the full edition. If a modifier stack could change the result, check the panel for guidance. Save your scene before large operations.

## Support & Feedback

[Report a Bug](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues/new?template=bug_report.yml) · [Request a Feature](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues/new?template=feature_request.yml) · [Browse Issues](https://github.com/CatherineGauss-gh/Array-Workshop-Lite/issues)

Please include your Blender version, add-on version, operating system and steps to reproduce the issue. Remove personal details from screenshots and logs.

## License

The add-on code is licensed under [GPL-3.0-or-later](LICENSE), as specified in the [extension manifest](array_workshop_lite/blender_manifest.toml). This code license does not grant permission to reuse the covers, illustrations, animations, documentation, practice scene or its models.
