import importlib.util
import math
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
bpy.types.WindowManager.blend_save_presets_test = bpy.props.PointerProperty(
    type=addon.BLENDSAVE_PG_settings
)
addon.get_settings = lambda context: context.window_manager.blend_save_presets_test


def close(a, b, tolerance=1e-5):
    if isinstance(a, (list, tuple)) or hasattr(a, "__len__"):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return abs(a - b) <= tolerance


def add(id_collection, id_name, data_path):
    return bpy.ops.wm.blend_save_presets_add_override(
        id_collection=id_collection, id_name=id_name, data_path=data_path
    )


test_root = Path(tempfile.mkdtemp(prefix="blend_save_presets_"))
try:
    scene = bpy.context.scene
    cube = bpy.data.objects["Cube"]
    material = cube.active_material
    original_blend_path = bpy.data.filepath
    original_render_output = "//original_output/"
    scene.render.filepath = original_render_output
    cube["my_prop"] = 1.5
    settings = bpy.context.window_manager.blend_save_presets_test

    settings.preset_1.blend_directory = str(test_root / "first")
    settings.preset_1.blend_filename = "scene_a"
    settings.preset_1.apply_render_output = True
    settings.preset_1.render_output = str(test_root / "renders_a")

    settings.preset_2.blend_directory = str(test_root / "second")
    settings.preset_2.blend_filename = "scene_b.blend"

    # Frame range: input 1 uses a range entirely after the scene's range to
    # exercise Blender's start/end clamping; input 2 follows the scene.
    scene.frame_start, scene.frame_end = 1, 250
    original_frame_range = (1, 250)
    settings.preset_1.apply_frame_range = True
    settings.preset_1.frame_start = 300
    settings.preset_1.frame_end = 400

    # Invalid range must cancel without saving.
    settings.preset_3.blend_directory = str(test_root / "third")
    settings.preset_3.blend_filename = "scene_c"
    settings.preset_3.apply_frame_range = True
    settings.preset_3.frame_start = 50
    settings.preset_3.frame_end = 10
    try:
        bpy.ops.wm.blend_save_presets_run(preset_index=3)
    except RuntimeError as error:
        assert "Frame End is before Frame Start" in str(error), error
    else:
        raise AssertionError("invalid frame range must be rejected")
    assert not (test_root / "third" / "scene_c.blend").exists()

    # Eyedropper copies the scene range into the input.
    assert bpy.ops.wm.blend_save_presets_capture_frame_range(preset_index=3) == {"FINISHED"}
    assert (settings.preset_3.frame_start, settings.preset_3.frame_end) == original_frame_range

    # --- path helpers -------------------------------------------------------
    assert addon.split_data_path('modifiers["A.b"].settings.quality') == (
        'modifiers["A.b"].settings', "quality", False
    )
    assert addon.split_data_path('pose.bones["B"]["my_prop"]') == (
        'pose.bones["B"]', "my_prop", True
    )
    assert addon.split_data_path("location") == ("", "location", False)
    color_path = 'nodes["Principled BSDF"].inputs[0].default_value'
    material_source = addon.locate_id(material.node_tree, color_path)
    assert material_source == ("materials", material.name, f"node_tree.{color_path}"), material_source

    # --- add overrides ------------------------------------------------------
    sources = [
        ("scenes", scene.name, "render.resolution_percentage"),
        ("objects", "Cube", "location"),
        ("objects", "Cube", "rotation_euler"),
        ("objects", "Cube", "display_type"),
        ("objects", "Cube", "hide_render"),
        ("objects", "Cube", '["my_prop"]'),
        material_source,
    ]
    for source in sources:
        assert add(*source) == {"FINISHED"}, source
    assert add(*sources[0]) == {"CANCELLED"}, "duplicate must be rejected"

    kinds = [override.value_kind for override in settings.overrides]
    assert kinds == [
        "INT", "FLOAT_ARRAY", "ANGLE_ARRAY", "ENUM", "BOOLEAN", "FLOAT", "COLOR"
    ], kinds
    assert settings.overrides[6].array_length == 4

    # A property that will be missing when saving must be skipped, not fatal.
    assert add("objects", "Cube", "scale") == {"FINISHED"}
    settings.overrides[7].id_name = "DoesNotExist"

    # Initial values equal the current values on every input.
    for _index, group in addon.iter_override_values(settings.overrides[0]):
        assert group.enabled and group.value_int == scene.render.resolution_percentage

    original_values = {
        "percentage": scene.render.resolution_percentage,
        "location": tuple(cube.location),
        "rotation": tuple(cube.rotation_euler),
        "display": cube.display_type,
        "hide_render": cube.hide_render,
        "my_prop": cube["my_prop"],
        "color": tuple(material.node_tree.nodes["Principled BSDF"].inputs[0].default_value),
    }

    # --- input 1 values -----------------------------------------------------
    overrides = settings.overrides
    overrides[0].input_1.value_int = 37
    location = list(overrides[1].input_1.value_float_array)
    location[:3] = [1.0, 2.0, 3.0]
    overrides[1].input_1.value_float_array = location
    rotation = list(overrides[2].input_1.value_angle_array)
    rotation[:3] = [0.0, 0.0, math.radians(45)]
    overrides[2].input_1.value_angle_array = rotation
    overrides[3].input_1.value_enum = "WIRE"
    overrides[4].input_1.value_bool = True
    overrides[5].input_1.value_float = 9.25
    overrides[6].input_1.value_color4 = (1.0, 0.0, 0.0, 1.0)

    # --- input 2: only resolution enabled -----------------------------------
    for override in overrides:
        override.input_2.enabled = False
    overrides[0].input_2.enabled = True
    overrides[0].input_2.value_int = 64

    first_result = bpy.ops.wm.blend_save_presets_run(preset_index=1)
    second_result = bpy.ops.wm.blend_save_presets_run(preset_index=2)
    file_a = test_root / "first" / "scene_a.blend"
    file_b = test_root / "second" / "scene_b.blend"

    assert first_result == {"FINISHED"}, first_result
    assert second_result == {"FINISHED"}, second_result
    assert file_a.is_file() and file_b.is_file()
    assert bpy.data.filepath == original_blend_path
    assert scene.render.filepath == original_render_output
    assert (scene.frame_start, scene.frame_end) == original_frame_range

    # Current file restored.
    assert scene.render.resolution_percentage == original_values["percentage"]
    assert close(cube.location, original_values["location"])
    assert close(cube.rotation_euler, original_values["rotation"])
    assert cube.display_type == original_values["display"]
    assert cube.hide_render == original_values["hide_render"]
    assert close(cube["my_prop"], original_values["my_prop"])
    assert close(
        material.node_tree.nodes["Principled BSDF"].inputs[0].default_value,
        original_values["color"],
    )

    # --- UI draw (mock layout: checks every drawn property exists) ----------
    class MockLayout:
        def __getattr__(self, name):
            if name in {"row", "column", "box"}:
                return lambda *args, **kwargs: MockLayout()
            return None

        def __setattr__(self, name, value):
            pass

        def label(self, **kwargs):
            pass

        def separator(self, **kwargs):
            pass

        def prop(self, data, attr, **kwargs):
            assert attr in data.bl_rna.properties, attr

        def operator(self, idname, **kwargs):
            module, name = idname.split(".")
            getattr(getattr(bpy.ops, module), name).get_rna_type()
            return MockLayout()

    addon.draw_preset_settings(MockLayout(), settings)
    assert settings.overrides[6].label == "Material > Principled BSDF > Base Color"

    # --- remove / clear -----------------------------------------------------
    assert bpy.ops.wm.blend_save_presets_remove_override(override_index=7) == {"FINISHED"}
    assert len(settings.overrides) == 7
    assert bpy.ops.wm.blend_save_presets_clear_overrides() == {"FINISHED"}
    assert len(settings.overrides) == 0

    # --- verify saved copies -----------------------------------------------
    bpy.ops.wm.open_mainfile(filepath=str(file_a))
    scene_a = bpy.context.scene
    cube_a = bpy.data.objects["Cube"]
    assert scene_a.render.resolution_percentage == 37
    assert close(cube_a.location, (1.0, 2.0, 3.0))
    assert close(cube_a.rotation_euler, (0.0, 0.0, math.radians(45)))
    assert cube_a.display_type == "WIRE"
    assert cube_a.hide_render is True
    assert close(cube_a["my_prop"], 9.25)
    assert close(
        cube_a.active_material.node_tree.nodes["Principled BSDF"].inputs[0].default_value,
        (1.0, 0.0, 0.0, 1.0),
    )
    assert scene_a.render.filepath == str(test_root / "renders_a")
    assert (scene_a.frame_start, scene_a.frame_end) == (300, 400)

    bpy.ops.wm.open_mainfile(filepath=str(file_b))
    cube_b = bpy.data.objects["Cube"]
    assert bpy.context.scene.render.resolution_percentage == 64
    assert (bpy.context.scene.frame_start, bpy.context.scene.frame_end) == original_frame_range
    assert close(cube_b.location, original_values["location"])
    assert cube_b.display_type == original_values["display"]

    print(
        "BLEND_SAVE_PRESETS_SMOKE_OK",
        {
            "saved_count": 2,
            "override_kinds": kinds,
            "current_file_restored": True,
            "copies_verified": True,
        },
    )
finally:
    del bpy.types.WindowManager.blend_save_presets_test
    addon.unregister()
    shutil.rmtree(test_root, ignore_errors=True)
