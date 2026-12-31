#!/usr/bin/env python3
"""Модели предметов, языки, рецепты крафта, тип урона, иконка."""
import json, os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RES = os.path.join(ROOT, "src/main/resources")
ASSETS = os.path.join(RES, "assets/tacguns")
DATA = os.path.join(RES, "data/tacguns")


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)


GUN_NAMES = {
    "glock17": ("Глок-17", "Glock 17"), "usp45": ("USP .45", "USP .45"), "m9": ("Беретта M9", "Beretta M9"),
    "deagle": ("Дигл (Desert Eagle)", "Desert Eagle"), "revolver": ("Револьвер .357", ".357 Revolver"),
    "mp5": ("MP5", "MP5"), "ump45": ("UMP-45", "UMP-45"), "p90": ("P90", "P90"), "uzi": ("УЗИ", "UZI"),
    "ak47": ("АК-47", "AK-47"), "m4a1": ("Эмка M4A1", "M4A1"), "m16a4": ("M16A4", "M16A4"),
    "scar_h": ("SCAR-H", "SCAR-H"), "aug": ("Steyr AUG", "Steyr AUG"), "famas": ("FAMAS", "FAMAS"),
    "awp": ("Снайперка AWP", "AWP"), "svd": ("СВД", "SVD Dragunov"), "kar98k": ("Карабин Kar98k", "Kar98k"),
    "m870": ("Дробовик Remington 870", "Remington 870"), "saiga12": ("Сайга-12", "Saiga-12"),
    "m249": ("Пулемёт M249", "M249 SAW"),
}
AMMO_NAMES = {
    "ammo_9mm": ("Патроны 9×19", "9×19mm Rounds"), "ammo_45acp": ("Патроны .45 ACP", ".45 ACP Rounds"),
    "ammo_50ae": ("Патроны .50 AE", ".50 AE Rounds"), "ammo_357": ("Патроны .357 Magnum", ".357 Magnum Rounds"),
    "ammo_57": ("Патроны 5.7×28", "5.7×28mm Rounds"), "ammo_556": ("Патроны 5.56×45", "5.56×45mm Rounds"),
    "ammo_762x39": ("Патроны 7.62×39", "7.62×39mm Rounds"), "ammo_762x51": ("Винтовочные 7.62", "7.62mm Rifle Rounds"),
    "ammo_338": ("Патроны .338 Lapua", ".338 Lapua Rounds"), "ammo_12gauge": ("Патроны 12 калибра", "12 Gauge Shells"),
}

K = {"I": "minecraft:iron_ingot", "B": "minecraft:iron_block", "D": "minecraft:black_dye",
     "P": "#minecraft:planks", "R": "minecraft:redstone", "G": "minecraft:gold_ingot",
     "L": "minecraft:glass_pane", "N": "minecraft:iron_nugget", "Y": "minecraft:green_dye",
     "S": "minecraft:sand"}

GUN_RECIPES = {
    "glock17": ["IIN", " DI", "  I"], "usp45": ["III", " DI", "  I"], "m9": ["III", " ND", "  I"],
    "deagle": ["GGG", " DG", "  I"], "revolver": ["III", " RI", " DP"],
    "mp5": ["III", "DII", " I "], "ump45": ["III", "DIN", " I "], "p90": ["ILI", "DII", "RI "],
    "uzi": ["III", " ID", " I "], "ak47": ["IIP", "PID", " I "], "m4a1": ["III", "DIL", " I "],
    "m16a4": ["III", "DIN", "DI "], "scar_h": ["III", "SIS", "DI "], "aug": ["LLI", "YIY", " I "],
    "famas": ["NNN", "DBI", " I "], "awp": [" L ", "BIY", "ID "], "svd": [" L ", "BIP", "PD "],
    "kar98k": ["  I", "PIP", "PD "], "m870": ["III", "PPD", "P  "], "saiga12": ["BII", "DID", " I "],
    "m249": ["BBI", "DIB", " IY"],
}

AMMO_RECIPES = {  # C медь, G порох, N железный самородок
    "ammo_9mm": ("CGN", 16), "ammo_45acp": ("CGNN", 16), "ammo_50ae": ("CCGNN", 12),
    "ammo_357": ("CGA", 12), "ammo_57": ("CGR", 20), "ammo_556": ("CCGN", 24),
    "ammo_762x39": ("CCGGN", 24), "ammo_762x51": ("CCCGGN", 20), "ammo_338": ("CCGGA", 8),
    "ammo_12gauge": ("CGNPD", 8),
}
AK = {"C": "minecraft:copper_ingot", "G": "minecraft:gunpowder", "N": "minecraft:iron_nugget",
      "A": "minecraft:gold_nugget", "R": "minecraft:redstone", "P": "minecraft:paper",
      "D": "minecraft:red_dye"}


def ingredient(s):
    return {"tag": s[1:]} if s.startswith("#") else {"item": s}


def check_unique():
    seen = {}
    for name, rows in GUN_RECIPES.items():
        for variant in (tuple(rows), tuple(r[::-1] for r in rows)):
            if seen.get(variant, name) != name:
                raise SystemExit(f"Одинаковые рецепты: {name} и {seen[variant]}")
            seen[variant] = name
    ms = [tuple(sorted(v[0])) for v in AMMO_RECIPES.values()]
    assert len(ms) == len(set(ms)), "одинаковые рецепты патронов"


def main():
    check_unique()
    for name in list(GUN_NAMES) + list(AMMO_NAMES):
        write(f"{ASSETS}/models/item/{name}.json", {"parent": "builtin/entity"})
    for lang, i in (("ru_ru", 0), ("en_us", 1)):
        d = {}
        for n, v in {**GUN_NAMES, **AMMO_NAMES}.items():
            d[f"item.tacguns.{n}"] = v[i]
        ru = lang == "ru_ru"
        d.update({
            "itemGroup.tacguns": "TacGuns: Оружие" if ru else "TacGuns",
            "key.categories.tacguns": "TacGuns (оружие)" if ru else "TacGuns",
            "key.tacguns.reload": "Перезарядка" if ru else "Reload",
            "key.tacguns.firemode": "Режим огня" if ru else "Fire mode",
            "tooltip.tacguns.damage": "Урон: %s" if ru else "Damage: %s",
            "tooltip.tacguns.ammo": "Патроны: %s / %s" if ru else "Ammo: %s / %s",
            "tooltip.tacguns.type": "Калибр: %s" if ru else "Caliber: %s",
            "hud.tacguns.auto": "АВТО" if ru else "AUTO",
            "hud.tacguns.semi": "ОДИНОЧНЫЙ" if ru else "SEMI",
            "hud.tacguns.pump": "ПОМПА" if ru else "PUMP",
            "hud.tacguns.bolt": "ЗАТВОР" if ru else "BOLT",
            "hud.tacguns.reloading": "Перезарядка..." if ru else "Reloading...",
            "subtitles.tacguns.shot": "Выстрел" if ru else "Gunshot",
            "subtitles.tacguns.mech": "Лязг оружия" if ru else "Gun handling",
            "death.attack.tacguns.bullet": "%1$s застрелен игроком %2$s" if ru else "%1$s was shot by %2$s",
            "death.attack.tacguns.bullet.item": "%1$s застрелен игроком %2$s из %3$s" if ru
            else "%1$s was shot by %2$s using %3$s",
        })
        write(f"{ASSETS}/lang/{lang}.json", d)
    for name, rows in GUN_RECIPES.items():
        keys = {c for r in rows for c in r if c != " "}
        write(f"{DATA}/recipes/{name}.json", {
            "type": "minecraft:crafting_shaped", "category": "equipment", "pattern": rows,
            "key": {c: ingredient(K[c]) for c in sorted(keys)}, "result": {"item": f"tacguns:{name}"}})
    for name, (items, count) in AMMO_RECIPES.items():
        write(f"{DATA}/recipes/{name}.json", {
            "type": "minecraft:crafting_shapeless", "category": "equipment",
            "ingredients": [ingredient(AK[c]) for c in items],
            "result": {"item": f"tacguns:{name}", "count": count}})
    write(f"{DATA}/damage_type/bullet.json",
          {"message_id": "tacguns.bullet", "exhaustion": 0.1, "scaling": "when_caused_by_living_non_player"})
    write(f"{RES}/pack.mcmeta", {"pack": {"description": "TacGuns resources", "pack_format": 15}})


if __name__ == "__main__":
    main()
