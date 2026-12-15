bl_info = {
    "name": "Blend Save Presets",
    "author": "hoyoung",
    "version": (1, 3, 0),
    "blender": (4, 2, 0),
    "location": "Properties > Output > Blend Save Presets",
    "description": "Save blend file copies using up to five destination presets",
    "category": "System",
}

import json
import os
from pathlib import Path

import bpy
from bpy.props import (
    BoolProperty,
    BoolVectorProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    IntVectorProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import AddonPreferences, Operator, Panel, PropertyGroup


PRESET_COUNT = 5
MAX_ARRAY_LENGTH = 32

VALUE_KINDS = (
    ("BOOLEAN", "Boolean", ""),
    ("INT", "Integer", ""),
    ("FLOAT", "Float", ""),
    ("ANGLE", "Angle", ""),
    ("STRING", "String", ""),
    ("ENUM", "Enum", ""),
    ("BOOLEAN_ARRAY", "Boolean Array", ""),
    ("INT_ARRAY", "Integer Array", ""),
    ("FLOAT_ARRAY", "Float Array", ""),
    ("ANGLE_ARRAY", "Angle Array", ""),
    ("COLOR", "Color", ""),
)
ARRAY_KINDS = {"BOOLEAN_ARRAY", "INT_ARRAY", "FLOAT_ARRAY", "ANGLE_ARRAY", "COLOR"}

# Dynamic enum items must stay referenced from Python, otherwise Blender may
# display garbage strings.
_enum_item_cache = {}


def _value_enum_items(self, _context):
    key = self.enum_items
    items = _enum_item_cache.get(key)
    if items is None:
        try:
            pairs = json.loads(key) if key else []
        except ValueError:
            pairs = []
        items = [
            (str(identifier), str(name), "", index)
            for index, (identifier, name) in enumerate(pairs)
        ] or [("NONE", "(none)", "", 0)]
        _enum_item_cache[key] = items
    return items


class BLENDSAVE_PG_override_value(PropertyGroup):
    """Value of one property override for one input."""

    enabled: BoolProperty(
        name="Apply",
        description="Apply this property value when saving this input",
        default=True,
    )
    enum_items: StringProperty(options={"HIDDEN"})

    value_bool: BoolProperty(name="Value")
    value_int: IntProperty(name="Value")
    value_float: FloatProperty(name="Value", precision=4)
    value_angle: FloatProperty(name="Value", subtype="ANGLE")
    value_string: StringProperty(name="Value")
    value_enum: EnumProperty(name="Value", items=_value_enum_items)
    value_bool_array: BoolVectorProperty(name="Value", size=MAX_ARRAY_LENGTH)
    value_int_array: IntVectorProperty(name="Value", size=MAX_ARRAY_LENGTH)
    value_float_array: FloatVectorProperty(
        name="Value", size=MAX_ARRAY_LENGTH, precision=4
    )
    value_angle_array: FloatVectorProperty(
        name="Value", size=MAX_ARRAY_LENGTH, subtype="EULER"
    )
    value_color3: FloatVectorProperty(name="Value", size=3, subtype="COLOR")
    value_color4: FloatVectorProperty(name="Value", size=4, subtype="COLOR")


class BLENDSAVE_PG_override(PropertyGroup):
    """A property registered from the right-click menu, shared by all inputs."""

    label: StringProperty(name="Label")
    id_collection: StringProperty(
        name="Data Collection",
        description="Name of the bpy.data collection that holds the data-block",
    )
    id_name: StringProperty(name="Data-Block")
    data_path: StringProperty(
        name="Data Path",
        description="Path to the property, relative to the data-block",
    )
    value_kind: EnumProperty(name="Type", items=VALUE_KINDS)
    array_length: IntProperty(name="Array Length", min=0, max=MAX_ARRAY_LENGTH)

    input_1: PointerProperty(type=BLENDSAVE_PG_override_value)
    input_2: PointerProperty(type=BLENDSAVE_PG_override_value)
    input_3: PointerProperty(type=BLENDSAVE_PG_override_value)
    input_4: PointerProperty(type=BLENDSAVE_PG_override_value)
    input_5: PointerProperty(type=BLENDSAVE_PG_override_value)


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
    apply_frame_range: BoolProperty(
        name="Apply Frame Range",
        description=(
            "Store this frame range in the saved blend copy; when off, the "
            "current scene's frame range is kept"
        ),
        default=False,
    )
    frame_start: IntProperty(
        name="Start",
        description="First frame stored in the saved copy",
        min=0,
        default=1,
    )
    frame_end: IntProperty(
        name="End",
        description="Last frame stored in the saved copy",
        min=0,
        default=250,
    )


class BLENDSAVE_PG_settings(PropertyGroup):
    preset_1: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_2: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_3: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_4: PointerProperty(type=BLENDSAVE_PG_preset)
    preset_5: PointerProperty(type=BLENDSAVE_PG_preset)
    overrides: CollectionProperty(type=BLENDSAVE_PG_override)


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


def mark_preferences_dirty(context):
    try:
        context.preferences.is_dirty = True
    except (AttributeError, TypeError):
        pass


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

    frame_range = None
    if preset.apply_frame_range:
        if preset.frame_end < preset.frame_start:
            raise ValueError(f"Input {index}: Frame End is before Frame Start")
        frame_range = (preset.frame_start, preset.frame_end)

    return destination, render_output, frame_range


def set_frame_range(scene, frame_start, frame_end):
    # Blender pushes the other end when start > end (or end < start), so set
    # start, then end, then start again to land on the exact range.
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    scene.frame_start = frame_start


# ---------------------------------------------------------------------------
# Property override helpers
# ---------------------------------------------------------------------------


def split_data_path(data_path):
    """Split a property path into (owner_path, identifier, is_custom).

    'modifiers["Cloth"].settings.quality' -> ('modifiers["Cloth"].settings', 'quality', False)
    'pose.bones["Bone"]["my_prop"]'       -> ('pose.bones["Bone"]', 'my_prop', True)
    """
    if data_path.endswith('"]'):
        start = data_path.rfind('["')
        if start < 0:
            raise ValueError(f"Unsupported data path: {data_path}")
        key = data_path[start + 2 : -2].replace('\\"', '"').replace("\\\\", "\\")
        return data_path[:start], key, True

    dot = data_path.rfind(".")
    if dot < 0:
        return "", data_path, False
    return data_path[:dot], data_path[dot + 1 :], False


def resolve_owner(id_block, owner_path):
    if not owner_path:
        return id_block
    return id_block.path_resolve(owner_path)


def iter_data_collections():
    for prop in bpy.types.BlendData.bl_rna.properties:
        if prop.type != "COLLECTION":
            continue
        collection = getattr(bpy.data, prop.identifier, None)
        if isinstance(collection, bpy.types.bpy_prop_collection):
            yield prop.identifier, collection


def locate_id(id_block, data_path):
    """Return (collection_name, id_name, data_path) addressable through bpy.data."""
    for collection_name, collection in iter_data_collections():
        try:
            if collection.get(id_block.name) == id_block:
                return collection_name, id_block.name, data_path
        except (TypeError, KeyError):
            continue

    # Embedded node trees (materials, worlds, lights, ...) are not in bpy.data.
    if getattr(id_block, "is_embedded_data", False):
        for collection_name, collection in iter_data_collections():
            for owner in collection:
                if getattr(owner, "node_tree", None) == id_block:
                    return collection_name, owner.name, f"node_tree.{data_path}"

    raise ValueError(f"Cannot locate data-block '{id_block.name}'")


def get_override_target(override):
    collection = getattr(bpy.data, override.id_collection, None)
    if collection is None:
        raise LookupError(f"Unknown data collection '{override.id_collection}'")
    id_block = collection.get(override.id_name)
    if id_block is None:
        raise LookupError(f"Data-block '{override.id_name}' not found")
    owner_path, identifier, is_custom = split_data_path(override.data_path)
    try:
        owner = resolve_owner(id_block, owner_path)
    except ValueError as error:
        raise LookupError(f"Path '{override.data_path}' not found") from error
    if is_custom:
        if identifier not in owner:
            raise LookupError(f"Custom property '{identifier}' not found")
    elif identifier not in owner.bl_rna.properties:
        raise LookupError(f"Property '{identifier}' not found")
    return owner, identifier, is_custom


def read_target_value(owner, identifier, is_custom):
    value = owner[identifier] if is_custom else getattr(owner, identifier)
    if hasattr(value, "to_list"):
        return value.to_list()
    if not isinstance(value, (bool, int, float, str)):
        return list(value)
    return value


def write_target_value(owner, identifier, is_custom, value):
    if is_custom:
        owner[identifier] = value
    else:
        setattr(owner, identifier, value)


def describe_rna_property(owner, identifier):
    """Return (kind, array_length, enum_pairs) for an RNA property."""
    prop = owner.bl_rna.properties[identifier]
    if prop.is_readonly:
        raise ValueError("Property is read-only")

    if prop.type == "ENUM":
        if prop.is_enum_flag:
            raise ValueError("Multi-select enum properties are not supported")
        pairs = [(item.identifier, item.name) for item in prop.enum_items]
        current = getattr(owner, identifier)
        if not pairs or current not in {identifier_ for identifier_, _ in pairs}:
            # Dynamic enum without static items: edit the identifier as text.
            return "STRING", 0, []
        return "ENUM", 0, pairs

    if prop.type == "STRING":
        return "STRING", 0, []

    if prop.type not in {"BOOLEAN", "INT", "FLOAT"}:
        raise ValueError(f"Property type '{prop.type}' is not supported")

    dimensions = [size for size in prop.array_dimensions if size]
    length = prop.array_length
    if length == 0:
        if prop.type == "FLOAT" and prop.unit == "ROTATION":
            return "ANGLE", 0, []
        return prop.type, 0, []

    if len(dimensions) > 1:
        raise ValueError("Multi-dimensional arrays are not supported")
    if length > MAX_ARRAY_LENGTH:
        raise ValueError(f"Arrays longer than {MAX_ARRAY_LENGTH} are not supported")

    if prop.type == "FLOAT":
        if prop.subtype in {"COLOR", "COLOR_GAMMA"} and length in {3, 4}:
            return "COLOR", length, []
        if prop.unit == "ROTATION":
            return "ANGLE_ARRAY", length, []
        return "FLOAT_ARRAY", length, []
    return f"{prop.type}_ARRAY", length, []


def describe_custom_property(owner, identifier):
    value = owner[identifier]
    if isinstance(value, bool):
        return "BOOLEAN", 0, []
    if isinstance(value, int):
        return "INT", 0, []
    if isinstance(value, float):
        subtype = custom_property_subtype(owner, identifier)
        return ("ANGLE" if subtype == "ANGLE" else "FLOAT"), 0, []
    if isinstance(value, str):
        return "STRING", 0, []
    if hasattr(value, "to_list"):
        items = value.to_list()
        if not items or any(isinstance(item, list) for item in items):
            raise ValueError("Only flat, non-empty arrays are supported")
        if len(items) > MAX_ARRAY_LENGTH:
            raise ValueError(f"Arrays longer than {MAX_ARRAY_LENGTH} are not supported")
        if all(isinstance(item, bool) for item in items):
            return "BOOLEAN_ARRAY", len(items), []
        if all(isinstance(item, int) for item in items):
            return "INT_ARRAY", len(items), []
        subtype = custom_property_subtype(owner, identifier)
        if subtype in {"COLOR", "COLOR_GAMMA"} and len(items) in {3, 4}:
            return "COLOR", len(items), []
        if subtype == "EULER":
            return "ANGLE_ARRAY", len(items), []
        return "FLOAT_ARRAY", len(items), []
    raise ValueError("This custom property type is not supported")


def custom_property_subtype(owner, identifier):
    try:
        return owner.id_properties_ui(identifier).as_dict().get("subtype", "")
    except (AttributeError, TypeError, KeyError):
        return ""


def stored_value_attr(kind, length):
    if kind == "COLOR":
        return "value_color4" if length == 4 else "value_color3"
    return {
        "BOOLEAN": "value_bool",
        "INT": "value_int",
        "FLOAT": "value_float",
        "ANGLE": "value_angle",
        "STRING": "value_string",
        "ENUM": "value_enum",
        "BOOLEAN_ARRAY": "value_bool_array",
        "INT_ARRAY": "value_int_array",
        "FLOAT_ARRAY": "value_float_array",
        "ANGLE_ARRAY": "value_angle_array",
    }[kind]


def get_stored_value(override, value_group):
    kind = override.value_kind
    length = override.array_length
    value = getattr(value_group, stored_value_attr(kind, length))
    if kind not in ARRAY_KINDS:
        return value
    items = list(value)[:length]
    if kind == "BOOLEAN_ARRAY":
        return [bool(item) for item in items]
    if kind == "INT_ARRAY":
        return [int(item) for item in items]
    return [float(item) for item in items]


def set_stored_value(override, value_group, value):
    kind = override.value_kind
    length = override.array_length
    attr = stored_value_attr(kind, length)
    if kind in ARRAY_KINDS and kind != "COLOR":
        padded = list(getattr(value_group, attr))
        padded[:length] = list(value)[:length]
        value = padded
    elif kind == "COLOR":
        value = list(value)[:length]
    elif kind == "STRING":
        value = str(value)
    setattr(value_group, attr, value)


def iter_override_values(override):
    for index in range(1, PRESET_COUNT + 1):
        yield index, getattr(override, f"input_{index}")


def is_property_animated(id_block, data_path):
    animation_data = getattr(id_block, "animation_data", None)
    if animation_data is None:
        return False
    if any(fcurve.data_path == data_path for fcurve in animation_data.drivers):
        return True

    action = animation_data.action
    if action is None:
        return False
    fcurves = ()
    try:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot

        channelbag = action_get_channelbag_for_slot(
            action, getattr(animation_data, "action_slot", None)
        )
        if channelbag is not None:
            fcurves = channelbag.fcurves
    except (ImportError, AttributeError, TypeError):
        fcurves = getattr(action, "fcurves", ())
    return any(fcurve.data_path == data_path for fcurve in fcurves)


def apply_overrides(settings, preset_index):
    """Apply enabled overrides of an input.

    Returns (restore_list, skipped_messages). The restore list must be passed to
    restore_overrides() after saving.
    """
    restore = []
    skipped = []
    for override in settings.overrides:
        value_group = getattr(override, f"input_{preset_index}")
        if not value_group.enabled:
            continue
        try:
            owner, identifier, is_custom = get_override_target(override)
            original = read_target_value(owner, identifier, is_custom)
            write_target_value(
                owner, identifier, is_custom, get_stored_value(override, value_group)
            )
        except (LookupError, AttributeError, TypeError, ValueError) as error:
            skipped.append(f"{override.label}: {error}")
            continue
        restore.append((owner, identifier, is_custom, original, override.label))
    return restore, skipped


def restore_overrides(restore):
    failed = []
    for owner, identifier, is_custom, original, label in reversed(restore):
        try:
            write_target_value(owner, identifier, is_custom, original)
        except (AttributeError, TypeError, ValueError, ReferenceError) as error:
            failed.append(f"{label}: {error}")
    return failed


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------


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
            destination, render_output, frame_range = resolve_preset(
                self.preset_index, preset
            )
        except ValueError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        scene = context.scene
        original_render_output = scene.render.filepath
        original_frame_range = (scene.frame_start, scene.frame_end)
        restore = []
        skipped = []
        restore_failed = []

        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            scene.render.filepath = (
                render_output if render_output is not None else original_render_output
            )
            if frame_range is not None:
                set_frame_range(scene, *frame_range)
            restore, skipped = apply_overrides(settings, self.preset_index)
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
            restore_failed = restore_overrides(restore)
            if (scene.frame_start, scene.frame_end) != original_frame_range:
                set_frame_range(scene, *original_frame_range)
            scene.render.filepath = original_render_output

        for message in skipped:
            print(f"[Blend Save Presets] Input {self.preset_index} skipped {message}")
        for message in restore_failed:
            print(f"[Blend Save Presets] Input {self.preset_index} restore failed {message}")

        if restore_failed:
            self.report(
                {"ERROR"},
                f"Input {self.preset_index} saved, but {len(restore_failed)} "
                "propert(ies) could not be restored (see console)",
            )
        elif skipped:
            self.report(
                {"WARNING"},
                f"Input {self.preset_index} saved: {destination} "
                f"({len(skipped)} propert(ies) skipped: {'; '.join(skipped)})",
            )
        else:
            self.report({"INFO"}, f"Input {self.preset_index} saved: {destination}")
        return {"FINISHED"}


class BLENDSAVE_OT_add_override(Operator):
    bl_idname = "wm.blend_save_presets_add_override"
    bl_label = "Add to Blend Save Presets"
    bl_description = (
        "Add this property to every Blend Save Presets input so a different "
        "value can be stored in each saved copy"
    )
    bl_options = {"REGISTER", "INTERNAL"}

    id_collection: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    id_name: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    data_path: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def execute(self, context):
        try:
            settings = get_settings(context)
        except RuntimeError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}

        for existing in settings.overrides:
            if (
                existing.id_collection == self.id_collection
                and existing.id_name == self.id_name
                and existing.data_path == self.data_path
            ):
                self.report({"INFO"}, f"'{existing.label}' is already added")
                return {"CANCELLED"}

        collection = getattr(bpy.data, self.id_collection, None)
        id_block = collection.get(self.id_name) if collection is not None else None
        if id_block is None:
            self.report({"ERROR"}, "Data-block not found")
            return {"CANCELLED"}
        if id_block.library is not None:
            self.report({"ERROR"}, "Linked data cannot be changed")
            return {"CANCELLED"}

        try:
            owner_path, identifier, is_custom = split_data_path(self.data_path)
            owner = resolve_owner(id_block, owner_path)
            if is_custom:
                kind, length, enum_pairs = describe_custom_property(owner, identifier)
                prop_name = identifier
            else:
                kind, length, enum_pairs = describe_rna_property(owner, identifier)
                prop_name = owner.bl_rna.properties[identifier].name or identifier
                if isinstance(owner, bpy.types.NodeSocket):
                    prop_name = f"{owner.node.name} > {owner.name}"
            current = read_target_value(owner, identifier, is_custom)
        except (ValueError, KeyError, AttributeError, TypeError) as error:
            self.report({"ERROR"}, f"Cannot add property: {error}")
            return {"CANCELLED"}

        override = settings.overrides.add()
        override.label = f"{id_block.name} > {prop_name}"
        override.id_collection = self.id_collection
        override.id_name = self.id_name
        override.data_path = self.data_path
        override.value_kind = kind
        override.array_length = length

        enum_items = json.dumps(enum_pairs) if enum_pairs else ""
        for _index, value_group in iter_override_values(override):
            value_group.enum_items = enum_items
            value_group.enabled = True
            set_stored_value(override, value_group, current)

        mark_preferences_dirty(context)
        if is_property_animated(id_block, self.data_path):
            self.report(
                {"WARNING"},
                f"Added '{override.label}', but it is animated or driven; the "
                "animation will override the stored value when the copy is opened",
            )
        else:
            self.report({"INFO"}, f"Added '{override.label}' to all inputs")
        return {"FINISHED"}


class BLENDSAVE_OT_remove_override(Operator):
    bl_idname = "wm.blend_save_presets_remove_override"
    bl_label = "Remove Property"
    bl_description = "Remove this property from every input"
    bl_options = {"REGISTER", "INTERNAL"}

    override_index: IntProperty(options={"HIDDEN"})

    def execute(self, context):
        settings = get_settings(context)
        if not 0 <= self.override_index < len(settings.overrides):
            return {"CANCELLED"}
        settings.overrides.remove(self.override_index)
        mark_preferences_dirty(context)
        return {"FINISHED"}


class BLENDSAVE_OT_clear_overrides(Operator):
    bl_idname = "wm.blend_save_presets_clear_overrides"
    bl_label = "Clear All Properties"
    bl_description = "Remove every added property from all inputs"
    bl_options = {"REGISTER", "INTERNAL"}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        settings = get_settings(context)
        settings.overrides.clear()
        mark_preferences_dirty(context)
        return {"FINISHED"}


class BLENDSAVE_OT_capture_frame_range(Operator):
    bl_idname = "wm.blend_save_presets_capture_frame_range"
    bl_label = "Use Scene Frame Range"
    bl_description = "Copy the current scene's frame range into this input"
    bl_options = {"REGISTER", "INTERNAL"}

    preset_index: IntProperty(min=1, max=PRESET_COUNT, default=1, options={"HIDDEN"})

    def execute(self, context):
        settings = get_settings(context)
        preset = getattr(settings, f"preset_{self.preset_index}")
        preset.frame_start = context.scene.frame_start
        preset.frame_end = context.scene.frame_end
        mark_preferences_dirty(context)
        return {"FINISHED"}


class BLENDSAVE_OT_capture_override(Operator):
    bl_idname = "wm.blend_save_presets_capture_override"
    bl_label = "Use Current Value"
    bl_description = "Store the property's current value in this input"
    bl_options = {"REGISTER", "INTERNAL"}

    override_index: IntProperty(options={"HIDDEN"})
    preset_index: IntProperty(min=1, max=PRESET_COUNT, default=1, options={"HIDDEN"})

    def execute(self, context):
        settings = get_settings(context)
        if not 0 <= self.override_index < len(settings.overrides):
            return {"CANCELLED"}
        override = settings.overrides[self.override_index]
        try:
            owner, identifier, is_custom = get_override_target(override)
            value = read_target_value(owner, identifier, is_custom)
            set_stored_value(
                override, getattr(override, f"input_{self.preset_index}"), value
            )
        except (LookupError, AttributeError, TypeError, ValueError) as error:
            self.report({"ERROR"}, f"{override.label}: {error}")
            return {"CANCELLED"}
        mark_preferences_dirty(context)
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------


def hovered_override_source(context):
    """Return (collection_name, id_name, data_path) for the hovered button or None."""
    hovered = getattr(context, "property", None)
    if not hovered:
        return None
    id_block, data_path, _index = hovered
    if not isinstance(id_block, bpy.types.ID) or not data_path:
        return None
    try:
        return locate_id(id_block, data_path)
    except ValueError:
        return None


def draw_button_context_menu(self, context):
    source = hovered_override_source(context)
    if source is None:
        return
    layout = self.layout
    layout.separator()
    operator = layout.operator(
        BLENDSAVE_OT_add_override.bl_idname, icon="FILE_TICK"
    )
    operator.id_collection, operator.id_name, operator.data_path = source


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


def draw_override_manager(layout, settings):
    box = layout.box()
    header = box.row()
    header.label(text="Saved Properties", icon="PROPERTIES")
    if settings.overrides:
        header.operator(
            BLENDSAVE_OT_clear_overrides.bl_idname, text="Clear All", icon="TRASH"
        )

    if not settings.overrides:
        box.label(text="Right-click a property > Add to Blend Save Presets", icon="INFO")
        return

    column = box.column(align=True)
    for index, override in enumerate(settings.overrides):
        row = column.row(align=True)
        row.label(text=override.label)
        path_row = row.row()
        path_row.enabled = False
        path_row.label(text=override.data_path)
        operator = row.operator(
            BLENDSAVE_OT_remove_override.bl_idname, text="", icon="X", emboss=False
        )
        operator.override_index = index


def draw_override_value(layout, override, override_index, value_group, preset_index):
    kind = override.value_kind
    attr = stored_value_attr(kind, override.array_length)

    row = layout.row(align=True)
    row.prop(value_group, "enabled", text="")
    body = row.row(align=True)
    body.active = value_group.enabled

    if kind in ARRAY_KINDS and kind != "COLOR":
        body.label(text=override.label)
        values = body.row(align=True)
        for component in range(override.array_length):
            values.prop(value_group, attr, index=component, text="")
    else:
        body.prop(value_group, attr, text=override.label)

    operator = row.operator(
        BLENDSAVE_OT_capture_override.bl_idname, text="", icon="EYEDROPPER"
    )
    operator.override_index = override_index
    operator.preset_index = preset_index


def draw_preset_settings(layout, settings):
    draw_override_manager(layout, settings)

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

        column.prop(preset, "apply_frame_range")
        frame_row = column.row(align=True)
        frame_row.active = preset.apply_frame_range
        frame_row.prop(preset, "frame_start")
        frame_row.prop(preset, "frame_end")
        operator = frame_row.operator(
            BLENDSAVE_OT_capture_frame_range.bl_idname, text="", icon="EYEDROPPER"
        )
        operator.preset_index = index

        if settings.overrides:
            properties = box.column(align=True)
            properties.label(text="Properties")
            for override_index, override in enumerate(settings.overrides):
                draw_override_value(
                    properties,
                    override,
                    override_index,
                    getattr(override, f"input_{index}"),
                    index,
                )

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
    BLENDSAVE_PG_override_value,
    BLENDSAVE_PG_override,
    BLENDSAVE_PG_preset,
    BLENDSAVE_PG_settings,
    BLENDSAVE_AP_preferences,
    BLENDSAVE_OT_run,
    BLENDSAVE_OT_add_override,
    BLENDSAVE_OT_remove_override,
    BLENDSAVE_OT_clear_overrides,
    BLENDSAVE_OT_capture_frame_range,
    BLENDSAVE_OT_capture_override,
    BLENDSAVE_PT_output_panel,
    BLENDSAVE_PT_sidebar_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.UI_MT_button_context_menu.append(draw_button_context_menu)


def unregister():
    bpy.types.UI_MT_button_context_menu.remove(draw_button_context_menu)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
