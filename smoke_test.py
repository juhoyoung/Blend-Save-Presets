import importlib.util
import shutil
import tempfile
from pathlib import Path

import bpy


addon_directory = Path(__file__).parent
spec = importlib.util.spec_from_file_location(
    "blend_save_presets",
    addon_directory / "__init__.py",
    submodule_search_locations=[str(addon_directory)],
)
addon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(addon)
addon.register()
bpy.types.Scene.blend_save_presets_test = bpy.props.PointerProperty(
    type=addon.BLENDSAVE_PG_settings
)
addon.get_settings = lambda context: context.scene.blend_save_presets_test

test_root = Path(tempfile.mkdtemp(prefix="blend_save_presets_"))
try:
    scene = bpy.context.scene
    original_blend_path = bpy.data.filepath
    original_render_output = "//original_output/"
    scene.render.filepath = original_render_output
    settings = scene.blend_save_presets_test

    settings.preset_1.blend_directory = str(test_root / "first")
    settings.preset_1.blend_filename = "scene_a"
    settings.preset_1.apply_render_output = True
    settings.preset_1.render_output = str(test_root / "renders_a")

    settings.preset_2.blend_directory = str(test_root / "second")
    settings.preset_2.blend_filename = "scene_b.blend"

    first_result = bpy.ops.wm.blend_save_presets_run(preset_index=1)
    second_result = bpy.ops.wm.blend_save_presets_run(preset_index=2)
    expected_files = [
        test_root / "first" / "scene_a.blend",
        test_root / "second" / "scene_b.blend",
    ]

    assert first_result == {"FINISHED"}, first_result
    assert second_result == {"FINISHED"}, second_result
    assert all(path.is_file() for path in expected_files), expected_files
    assert bpy.data.filepath == original_blend_path
    assert scene.render.filepath == original_render_output

    print(
        "BLEND_SAVE_PRESETS_SMOKE_OK",
        {
            "saved_count": len(expected_files),
            "current_file_unchanged": bpy.data.filepath == original_blend_path,
            "render_output_restored": scene.render.filepath == original_render_output,
        },
    )
finally:
    del bpy.types.Scene.blend_save_presets_test
    addon.unregister()
    shutil.rmtree(test_root, ignore_errors=True)
