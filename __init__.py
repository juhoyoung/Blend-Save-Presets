bl_info = {
    "name": "Blend Save Presets",
    "author": "hoyoung",
    "version": (1, 1, 1),
    "blender": (4, 2, 0),
    "location": "Properties > Output > Blend Save Presets",
    "description": "Save blend file copies using up to five destination presets",
    "category": "System",
}

import os
from pathlib import Path

import bpy
from bpy.props import BoolProperty, IntProperty, PointerProperty, StringProperty
from bpy.types import AddonPreferences, Operator, Panel, PropertyGroup


PRESET_COUNT = 5


class BLENDSAVE_PG_preset(PropertyGroup):
    blend_directory: StringProperty(
        name="Blend Folder",
        description="Folder where the blend copy will be saved",
        subtype="DIR_PATH",
        default="",
    )
    blend_filename: StringProperty(
        name="File Name",
        description="Blend file name; .blend is added automatically when omitted",
        default="",
    )
    apply_render_output: BoolProperty(
        name="Apply Render Output",
        description="Store this render output path in the saved blend copy",
        default=False,
    )
    render_output: StringProperty(
        name="Render Output",
        description="Render output folder or file prefix stored in the saved copy",
        subtype="FILE_PATH",
        default="",
    )


class BLENDSAVE_PG_settings(PropertyGroup):
    preset_1: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_2: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_3: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_4: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_5: PointerProperty(type=BLENDSAVE_PG_preset)


class BLENDSAVE_AP_preferences(AddonPreferences):
    bl_idname = __package__

    settings: PointerProperty(type=BLENDSAVE_PG_settings)

    def draw(self, context):
        draw_preset_settings(self.layout, self.settings)


def iter_presets(settings):
    for index in range(1, PRESET_COUNT + 1):
        yield index, getattr(settings, f"preset_{index}")


def get_settings(context):
    addon = context.preferences.addons.get(__package__)
    if addon is None:
        raise RuntimeError("Blend Save Presets preferences are unavailable")
    return addon.preferences.settings


def normalized_filename(filename):
    filename = filename.strip()
    if not filename:
        raise ValueError("File Name is empty")
    if filename != os.path.basename(filename):
        raise ValueError("File Name must not contain a folder path")
    if not filename.lower().endswith(".blend"):
        filename += ".blend"
    return filename


def resolve_preset(index, preset):
    if not preset.blend_directory.strip():
        raise ValueError(f"Input {index}: Blend Folder is empty")

    directory = Path(bpy.path.abspath(preset.blend_directory)).expanduser()
    filename = normalized_filename(preset.blend_filename)
    destination = directory / filename

    render_output = None
    if preset.apply_render_output:
        if not preset.render_output.strip():
            raise ValueError(f"Input {index}: Render Output is empty")
        render_output = bpy.path.abspath(preset.render_output)

    return destination, render_output


class BLENDSAVE_OT_run(Operator):
    bl_idname = "wm.blend_save_presets_run"
    bl_label = "Save Input"
    bl_description = "Save a blend copy using this input"
    bl_options = {"REGISTER"}

    preset_index: IntProperty(
        name="Input",
        min=1,
        max=PRESET_COUNT,
        default=1,
        options={"HIDDEN"},
    )

    def execute(self, context):
        try:
            settings = get_settings(context)
        except RuntimeError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        preset = getattr(settings, f"preset_{self.preset_index}")
        try:
            destination, render_output = resolve_preset(self.preset_index, preset)
        except ValueError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        scene = context.scene
        original_render_output = scene.render.filepath

        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            scene.render.filepath = (
                render_output if render_output is not None else original_render_output
            )
            result = bpy.ops.wm.save_as_mainfile(
                filepath=str(destination),
                copy=True,
                check_existing=False,
            )
            if "FINISHED" not in result:
                raise RuntimeError(
                    f"Input {self.preset_index}: Blender did not save the file"
                )
        except (OSError, RuntimeError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        finally:
            scene.render.filepath = original_render_output

        self.report({"INFO"}, f"Input {self.preset_index} saved: {destination}")
        return {"FINISHED"}


class BLENDSAVE_PT_output_panel(Panel):
    bl_label = "Blend Save Presets"
    bl_idname = "BLENDSAVE_PT_output_panel"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "output"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        try:
            settings = get_settings(context)
        except RuntimeError:
            self.layout.label(text="Preferences unavailable", icon="ERROR")
            return
        draw_preset_settings(self.layout, settings)


def draw_preset_settings(layout, settings):
    for index, preset in iter_presets(settings):
        box = layout.box()
        box.label(text=f"Input {index}")

        column = box.column(align=True)
        column.prop(preset, "blend_directory")
        column.prop(preset, "blend_filename")
        column.prop(preset, "apply_render_output")

        render_row = column.row()
        render_row.active = preset.apply_render_output
        render_row.prop(preset, "render_output")

        operator = box.operator(
            BLENDSAVE_OT_run.bl_idname,
            text=f"Save Input {index}",
            icon="FILE_TICK",
        )
        operator.preset_index = index


class BLENDSAVE_PT_sidebar_panel(Panel):
    bl_label = "Blend Save Presets"
    bl_idname = "BLENDSAVE_PT_sidebar_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Blend Save"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        for index in range(1, PRESET_COUNT + 1):
            operator = layout.operator(
                BLENDSAVE_OT_run.bl_idname,
                text=f"Save Input {index}",
                icon="FILE_TICK",
            )
            operator.preset_index = index


classes = (
    BLENDSAVE_PG_preset,
    BLENDSAVE_PG_settings,
    BLENDSAVE_AP_preferences,
    BLENDSAVE_OT_run,
    BLENDSAVE_PT_output_panel,
    BLENDSAVE_PT_sidebar_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
