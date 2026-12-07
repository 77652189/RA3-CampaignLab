"""The game's data on a unit, one name for all of it: a facade re-exporting the readers in engine/data/ (source:
template location, the inheritFrom chain, defines; merge; weapons; armor; modifiers; production; ocl; stats: movement
and vision; powers; module_reads), each module the home of its names. The lift and knock-back runtime that once lived
here is engine.objects.knock."""
from engine.data.source import (  # noqa: F401  (the old home's names: template location, the chain, defines)
    DEFINE, GLOBAL_DEFINES, HERE, INDEX, SAGEXML, _chain, _inherited, _reads, _sdk_source, _text, _xml, defines,
    edit_kinds, equivalent_to, expand, labpaths, number, parent, retail_xml, xml_chain)
# the block readers are the template port's (public there; review ss #5: one duration parser, '500ms' too)
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num, secs as _secs  # noqa: F401
from engine.data.merge import BODY, _ModuleTemplates, module_blocks  # noqa: F401  (the effective module tree)
from engine.data.weapons import (  # noqa: F401  (weapons, the fire rhythm, the combat cache)
    _ally_scalar, _clip_frames, COMBAT_CACHE, declared_weapons, fight, _fight_data, FPS, _frames, HIT_NUGGETS,
    _own_weapons, _pct, _pre_per_clip, read_fight, _regular_scatter, _resolve, self_projectile_speed, _shot_times,
    special_weapon, template_weapons, weapon_blasts, _weapon_files, weapon_sets, weapon_table, _weapons)
from engine.data.armor import (  # noqa: F401  (armour)
    ARMOR, ARMOR_DEFAULT, _armors, flank, FLANK_KEYS, frozen_armor, percent)
from engine.data.modifiers import (  # noqa: F401  (attribute modifiers, status bits)
    ACTING_BITS, ACTING_TYPES, effect, modifier, _retail_modifier_blocks, RETAIL_MODIFIERS, shielded, speed_scale,
    stack, status_bits, _triggers, upgrade_mods)
from engine.data.production import (  # noqa: F401  (production, command sets, upgrades)
    build_button, built, command_set, COMMAND_SETS, COMMANDS, _commands, energy, exit_of, menu, needs, production,
    _ProductionTemplates, _read_commands, tech_receivers, upgrade_cost, upgrade_menu, upgrade_needs, _upgrade_table,
    upgrade_type, UPGRADES, _with_includes)
from engine.data.ocl import (  # noqa: F401  (object creation lists)
    empty_ocl, _game_object, iron_curtain_ocl, _ocl, ocl_objects, ocl_power, ocl_round, _ocl_table, ocl_wrecks,
    _wreck_memo)
from engine.data.stats import (  # noqa: F401  (movement and vision: the units table)
    _block_of, _build, CACHE, _cached, CLEAR_HEIGHT, DEFAULTS, fly_height, _head, kind_of, locomotor_of, LOCOMOTORS,
    MissingData, _own_fields, _radii, radius, read_xml, require_data, resolve, _resolved, _retail_radius, stats,
    _surfaces, table, turning, _turning_memo, units)
from engine.data.powers import (  # noqa: F401  (special powers)
    assemble, command_power, movement_power, nugget_disguise_power, nugget_self_power, PACK_EXTRA_FRAMES, power_rules,
    power_target_type, press_records, replace_self, replace_unpack_frames, _retail_power_heads, self_module_power,
    weapon_fire_ability)
from engine.data.module_reads import (  # noqa: F401  (the modules' own small readers)
    _acquire, acquire, assigned_repair_rate, bridge_generation_counts, bridge_pair_generation_counts, _dies_of,
    engineer_contain, _flee_memo, hit_reaction, _hp_memo, invis_broadcast, LIFE_FPS, lift_module, lose_health,
    manager_proxy_health, max_health, meta_impact_body, meta_impact_resistance, passive_area, pick_weapons,
    prop_death, _prop_memo, queue_dock, run_off_map, self_projectile_ground_weapon, wall_builder_start)
