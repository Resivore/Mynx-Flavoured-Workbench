"""Verify selected changes in packaged server data and compare decoded Abbey templates."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[1]
sys.path.insert(0, str(ROOT / "projects/ribbits-26.2/tools"))
from private_resource_tools import scan_nbt

BASE = "resourcepacks/matcha_flavoured_1_12_5/"
REPAIRS = "resourcepacks/advancement_repairs/"
LAYERS = {
    "matcha-intrinsic-update-compat": "",
    "matcha-frost-protection": "",
    "coal-consolidation": "resourcepacks/coal_recipes/",
    "enderscape-integration": "resourcepacks/enderscape_integration/",
    "matcha-heart-death-compat": "resourcepacks/heart_progression/",
    "mynx-matcha-trade-tweaks": "resourcepacks/mynx_matcha_trade_tweaks/",
    "matcha-vanilla-village-restoration": "resourcepacks/vanilla_villages/",
}
ABBEY = {"entrances/tutorial": 1, "rooms/drawbridge": 1, "rooms/quad_spawn_walkways": 2,
         "rooms/spider_triple_walkway": 2, "rooms/water_and_lava": 2, "rooms/waterfall": 2}


def current(project):
    status = json.loads((project / "WORKBENCH_STATUS.json").read_bytes())
    artifact = status["state"]["releases"]["current"]["artifact"]
    jar = project / "artifacts" / artifact["filename"]
    assert hashlib.sha256(jar.read_bytes()).hexdigest() == artifact["sha256"], jar
    return jar


def layer(data, archive, prefix):
    meta = prefix + "pack.mcmeta"
    if meta in archive.NameToInfo:
        for rule in json.loads(archive.read(meta)).get("filter", {}).get("block", []):
            for key in list(data):
                _, namespace, path = key.split("/", 2)
                if re.fullmatch(rule.get("namespace", ".*"), namespace) and re.fullmatch(rule.get("path", ".*"), path):
                    del data[key]
    for name in archive.namelist():
        if name.startswith(prefix + "data/") and name[len(prefix):].count("/") >= 2 and not name.endswith("/"):
            data[name[len(prefix):]] = archive.read(name)


def check_abbey(data, publisher):
    for name, count in ABBEY.items():
        key = f"data/minecraft/structure/abbey/default/{name}.nbt"
        original = gzip.decompress(publisher.read(key))
        final = gzip.decompress(data[key])
        before, after = scan_nbt(original, key), scan_nbt(final, key)
        assert before.strings.keys() == after.strings.keys()
        changes = [p for p in before.strings if before.strings[p] != after.strings[p]]
        assert len(changes) == count, (key, changes)
        expected = original
        for tag in reversed(before.named_tags):
            p = tag["path"]
            if p not in changes:
                continue
            assert p[0] == "blocks" and p[2:] == ("nbt", "pool")
            assert before.strings[p[:-1] + ("id",)] == "minecraft:jigsaw"
            old, new = before.strings[p], after.strings[p]
            suffix = "entrace_rooms" if name == "entrances/tutorial" else "dungeon"
            target = "entrance_rooms" if suffix == "entrace_rooms" else "dungeon_rooms"
            assert old.endswith("/" + suffix) and new == old[:-len(suffix)] + target
            ns, pool = new.split(":") if ":" in new else ("minecraft", new)
            assert f"data/{ns}/worldgen/template_pool/{pool}.json" in data
            enc = new.encode()
            expected = expected[:tag["payload_start"]] + struct.pack(">H", len(enc)) + enc + expected[tag["end"]:]
            pos = tuple(before.ints[p[:2] + ("pos", f"[{i}]")] for i in range(3))
            print(f"{name} {pos} {old} -> {new}")
        # Exact decompressed equality also covers numeric types, arrays and compound order.
        assert final == expected, key


def check_foods(data, publisher):
    update = "data/matcha/function/update_old_items/update_held_item.mcfunction"
    before, after = publisher.read(update).decode().splitlines(), data[update].decode().splitlines()
    assert len(before) == len(after)
    altered = [(a, b) for a, b in zip(before, after) if a != b]
    assert len(altered) == 2
    for name in ["ice_cream", "milk_bottle", "pickled_potatoes"]:
        recipe = f"data/matcha/recipe/food/crafting/{name}.json"
        result = json.loads(data[recipe])["result"]
        patch = result["components"]
        expected = json.loads(publisher.read(recipe))["result"]
        consumable = expected["components"]["minecraft:consumable"]
        if name == "ice_cream":
            del expected["components"]["minecraft:use_remainder"]
        elif name == "milk_bottle":
            consumable["consume_seconds"] = 0.8
        else:
            consumable["on_consume_effects"][0]["effects"][0]["duration"] = 96
            expected["components"]["minecraft:lore"][0]["text"] = "\ue030" * 4
        assert result == expected, name
        entry = json.loads(data[f"data/matcha/loot_table/food/matcha/{name}.json"])["pools"][0]["entries"][0]
        assert entry["name"] == result["id"] and entry["functions"][0]["components"] == patch
        mod = json.loads(data[f"data/matcha_item/item_modifier/modify/{name}.json"])["components"]
        if name == "ice_cream":
            assert mod.pop("!minecraft:use_remainder") == {}
        assert mod == patch
        if name != "milk_bottle":
            assignment, = [b for a, b in altered if f'item.kleispack.{name}"' in a]
            assert json.loads(assignment.split(" item set value ")[1]) == result


def check_recipes_and_effects(data, publisher, game):
    for name, shape, ingredients, result, count in [
        ("matcha:crafting/scaffolding_from_sticks", ["I~I", "I I", "I I"], {"I": "stick", "~": "string"}, "scaffolding", 4),
        ("minecraft:scaffolding", ["I~I", "I I", "I I"], {"I": "bamboo", "~": "string"}, "scaffolding", 8),
        ("matcha:crafting/bucket_from_copper", ["# #", " # "], {"#": "copper_ingot"}, "bucket", 1),
        ("minecraft:saddle", [" X ", "X#X"], {"X": "leather", "#": "copper_ingot"}, "saddle", 1),
        ("matcha:crafting/podzol", ["DF", "FD"], {"D": "dirt", "F": "leaf_litter"}, "podzol", 2),
        ("matcha:crafting/cobbled_deepslate", ["#X#", "XDX", "#X#"], {"#": "flint", "X": "clay_ball", "D": "cobbled_deepslate"}, "cobbled_deepslate", 4)
    ]:
        ns, path = name.split(":")
        value = json.loads(data[f"data/{ns}/recipe/{path}.json"])
        assert value["type"] == "minecraft:crafting_shaped" and value["pattern"] == shape, name
        assert value["key"] == {k: "minecraft:" + v for k, v in ingredients.items()}, name
        assert value["result"]["id"] == "minecraft:" + result and value["result"].get("count", 1) == count
    kiln = json.loads(data["data/matcha/recipe/kiln/polished_deepslate.json"])
    assert (kiln["type"], kiln["ingredient"], kiln["result"], kiln["cookingtime"], kiln["experience"]) == (
        "minecraft:smoking", "minecraft:deepslate", {"id": "minecraft:polished_deepslate"}, 200, 0.1)
    for ns, name in [("minecraft", "soul_speed"), ("matcha", "traversal")]:
        path = f"data/{ns}/enchantment/{name}.json"
        source = publisher if path in publisher.NameToInfo else game
        expected = json.loads(source.read(path))
        effects = [e["effect"] for e in expected["effects"]["minecraft:location_changed"]
                   if e["effect"]["type"] == "minecraft:change_item_damage"]
        assert len(effects) == 1 and effects[0]["amount"] == 1
        effects[0]["amount"] = 0.25
        assert expected == json.loads(data[path])
    path = "data/minecraft/loot_table/entities/ghast.json"
    ghast = json.loads(publisher.read(path))
    for p in ghast["pools"][:2]:
        p["conditions"] = [{"condition": "minecraft:killed_by_player"}]
    assert ghast == json.loads(data[path])
    path = "data/minecraft/loot_table/blocks/beetroots.json"
    crop = json.loads(data[path])
    group = crop["pools"][0]["entries"][0]["children"].pop(0)
    assert group["conditions"][0]["predicate"] == {"minecraft:entity_type": "minecraft:villager"}
    assert crop == json.loads(publisher.read(path))


def verify(artifact, minecraft):
    with ZipFile(artifact) as jar, ZipFile(minecraft) as game, ZipFile(PROJECT / "upstream/MF_1_12_5_26_2.zip") as publisher:
        data = {}
        layer(data, game, "")
        layer(data, jar, BASE)
        prior_paths = set(data)
        layer(data, jar, REPAIRS)
        edited = {k[len(REPAIRS):]: jar.read(k) for k in jar.namelist()
                  if k.startswith(REPAIRS + "data/") and not k.endswith("/")}
        for project, prefix in LAYERS.items():
            with ZipFile(current(ROOT / "projects" / project)) as downstream:
                layer(data, downstream, prefix)
        for path, contents in edited.items():
            assert data.get(path) == contents, f"Effective override collision: {path}"

        def resolve(kind, rid):
            ns, path = (rid if ":" in rid else "minecraft:" + rid).split(":", 1)
            return json.loads(data[f"data/{ns}/{kind}/{path}.json"])

        def recipe(rid):
            return resolve("recipe", rid)

        def unlock(adv, rid):
            assert rid in resolve("advancement", "matcha:recipe_unlocks/" + adv)["rewards"]["recipes"]

        for name, ingredients in [("brown_dye_from_orange_black", ["orange_dye", "black_dye"]),
                                  ("green_dye_from_yellow_blue", ["yellow_dye", "blue_dye"])]:
            rid = "matcha:crafting/" + name
            value = recipe(rid)
            assert sorted(value["ingredients"]) == sorted("minecraft:" + i for i in ingredients)
            assert value["result"] == {"id": "minecraft:" + name.split("_from")[0], "count": 2}
            adv = resolve("advancement", "matcha:recipe_unlocks/" + name)
            assert len(adv["requirements"]) == 1 and set(adv["requirements"][0]) == adv["criteria"].keys()
            assert {c["conditions"]["items"][0]["items"] for c in adv["criteria"].values()} == set(value["ingredients"])
            unlock(name, rid)
        for adv, rid in [("string", "crafting/scaffolding_from_sticks"), ("leaf_litter", "crafting/podzol"),
                         ("copper_ingot", "crafting/bucket_from_copper"), ("steel_alloy", "crafting/bucket_from_steel"),
                         ("iron_ingot", "crafting/bucket_from_iron"), ("flint", "crafting/cobbled_deepslate"),
                         ("cobbled_deepslate", "kiln/polished_deepslate"), ("wheat_and_dry_grass", "crafting/wheat_from_tall_dry_grass"),
                         ("red_mushroom", "food/crafting/pickled_red_mushrooms"), ("red_mushroom", "food/crafting/red_mushroom_stroganoff")]:
            unlock(adv, "matcha:" + rid)
            recipe("matcha:" + rid)
        assert "data/matcha/recipe/crafting/ramen.json" not in data
        assert "data/matcha/recipe/crafting/cobbled_deepslate_from_slabs.json" not in data
        for rid in ["matcha:food/crafting/uncooked_ramen", "matcha:food/oven/ramen", "matcha:smithing/warding_sword"]:
            recipe(rid)
        for key in data:
            if key.startswith("data/matcha/advancement/") and key.endswith(".json"):
                adv = json.loads(data[key])
                for rid in adv.get("rewards", {}).get("recipes", []):
                    recipe(rid)
                for criterion in adv["criteria"].values():
                    cond = criterion.get("conditions", {})
                    if criterion["trigger"] in ("minecraft:recipe_crafted", "minecraft:recipe_unlocked"):
                        rid = cond.get("recipe_id") or cond["recipe"]
                        ns, path = (rid if ":" in rid else "minecraft:" + rid).split(":", 1)
                        # Legacy criteria on untouched publisher advancements can already
                        # refer to retired 1.12 IDs. Detect every newly dangling reference.
                        if key in edited or f"data/{ns}/recipe/{path}.json" in prior_paths:
                            recipe(rid)
        first = resolve("advancement", "matcha:hell/craft_blessing")
        book = resolve("advancement", "matcha:recipe_unlocks/hell_bound_book")["rewards"]["recipes"]
        assert {c["conditions"]["recipe_id"] for c in first["criteria"].values()} == set(book)
        assert len(book) == 23 and len(first["requirements"]) == 1 and len(first["requirements"][0]) == 23
        assert set(first["requirements"][0]) == first["criteria"].keys()
        for name in ("silver_sword", "warding_shield"):
            key = f"data/matcha/recipe/smithing/{name}.json"
            expected = json.loads(publisher.read(key))
            expected["template"], expected["addition"] = expected["addition"], expected["template"]
            assert json.loads(data[key]) == expected
        stone = recipe("matcha:crafting/warding_stone")["result"]
        refund = resolve("loot_table", "matcha:misc/warding_stone")["pools"][0]
        entry, = refund["entries"]
        assert refund["rolls"] == stone["count"] == 1 and entry["name"] == stone["id"]
        assert entry["functions"] == [{"function": "minecraft:set_components", "components": stone["components"]}]
        check_recipes_and_effects(data, publisher, game)
        check_foods(data, publisher)
        check_abbey(data, publisher)
        print(f"Checked {len(edited)} packaged overlay members across {len(LAYERS)} downstream layers.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-jar", type=Path)
    parser.add_argument("--minecraft-jar", type=Path, default=Path.home() / ".gradle/caches/fabric-loom/26.2/minecraft-merged.jar")
    args = parser.parse_args()
    verify(args.data_jar or current(PROJECT), args.minecraft_jar)
