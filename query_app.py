import fnmatch
import os
import re
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

BASE_DIR = Path(__file__).resolve().parent

SLOT_NAMES = {
    0: "头盔",
    1: "衣服",
    2: "腰带",
    3: "武器",
    4: "鞋子",
    5: "护腕",
    6: "护身符",
    7: "戒指",
    8: "项链",
    9: "玉佩",
}

SLOT_NAME_TO_ID = {name: slot_id for slot_id, name in SLOT_NAMES.items()}

SLOT_KEYS = {
    0: "Helm",
    1: "Armor",
    2: "Belt",
    3: "Weapon",
    4: "Boots",
    5: "Cuff",
    6: "Amulet",
    7: "Ring",
    8: "Necklace",
    9: "Pendant",
}

MODE_DISPLAY = {
    "slot": "按部位查询魂石",
    "item": "按道具查询部位",
    "star": "查询星魂升级材料",
    "xingyun": "查询星蕴升级材料",
}

MODE_KEY_BY_LABEL = {label: key for key, label in MODE_DISPLAY.items()}

LEVEL_GROUP_ORDER = ["全部", "39级", "49级", "其他"]


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ["utf-8-sig", "utf-8", "gbk", "cp936", "gb18030", "latin1"]:
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin1", errors="ignore")


def _extract_table_block(text: str, marker: str) -> str:
    start = text.find(marker)
    if start < 0:
        raise ValueError(f"未找到标记: {marker}")
    brace_start = text.find("{", start)
    if brace_start < 0:
        raise ValueError(f"未找到表块起始位置: {marker}")
    depth = 0
    in_long_string = False
    i = brace_start
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if not in_long_string and ch == "[" and nxt == "[":
            in_long_string = True
            i += 2
            continue
        if in_long_string and ch == "]" and nxt == "]":
            in_long_string = False
            i += 2
            continue
        if not in_long_string:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[brace_start : i + 1]
        i += 1
    raise ValueError(f"无法解析表块: {marker}")


def _parse_lua_table(text: str):
    cleaned = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("--"):
            continue
        cleaned.append(line)
    text = "\n".join(cleaned)

    if text.startswith("return"):
        text = text[6:].strip()

    if text.startswith("local"):
        text = re.sub(r"^local\s+\w+\s*=\s*", "", text, count=1)

    table_text = text.strip()
    if table_text.startswith("{"):
        table_text = table_text[1:-1].strip()

    result = {}
    current_key = None
    current = None
    current_is_array = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("--"):
            continue

        if line.startswith("{") and line.endswith("}") and not line.startswith("["):
            continue

        m = re.match(r"^\[(\d+)\]\s*=\s*\{$", line)
        if m:
            current_key = int(m.group(1))
            current = {}
            current_is_array = False
            result[current_key] = current
            continue

        if line == "{":
            current_key = None
            current = {}
            current_is_array = True
            result[len(result)] = current
            continue

        if line == "}":
            current = None
            continue

        if current is None:
            continue

        m = re.match(r'^(?:\["([^"]+)"\]|\[\'([^\']+)\'\]|(\w+))\s*=\s*(.+)$', line)
        if not m:
            continue
        key = m.group(1) or m.group(2) or m.group(3)
        value = m.group(4).rstrip(",")
        if value.startswith("[[") and value.endswith("]]"):
            parsed_value = value[2:-2]
        elif value.startswith('"') and value.endswith('"'):
            parsed_value = value[1:-1]
        elif value.startswith("'") and value.endswith("'"):
            parsed_value = value[1:-1]
        elif re.fullmatch(r"-?\d+", value):
            parsed_value = int(value)
        else:
            parsed_value = value
        current[key] = parsed_value

    return result


def _parse_tab_file(text: str):
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    headers = [h.strip() for h in lines[0].split("\t")]
    rows = []
    for line in lines[1:]:
        parts = line.split("\t")
        row = {}
        for i, header in enumerate(headers):
            raw = parts[i].strip() if i < len(parts) else ""
            row[header] = int(raw) if raw.isdigit() else raw
        rows.append(row)
    return rows


def _find_tab_by_headers(folder: Path, required: set):
    for p in folder.rglob("*.tab"):
        try:
            with p.open("r", encoding="utf-8", errors="ignore") as f:
                header = f.readline()
                if not header:
                    continue
                headers = {h.strip() for h in header.split("\t")}
                if required.issubset(headers):
                    return p
        except Exception:
            continue
    return None


def _find_tab_by_name(folder: Path, patterns):
    for p in folder.rglob("*.tab"):
        name = p.name.lower()
        for pattern in patterns:
            if fnmatch.fnmatch(name, pattern.lower()):
                return p
    return None


def _find_tab_by_content(folder: Path, config_type: str):
    for p in folder.rglob("*.tab"):
        try:
            rows = _parse_tab_file(_read_text(p))
        except Exception:
            continue
        if not rows:
            continue
        if detect_config_type(rows[0]) == config_type:
            return p
    return None


def load_from_tab_folder(folder: Path):
    """直接从包含 .tab 的目录构建 data 结构，优先寻找标准表名或者根据表头匹配。"""
    folder = Path(folder)
    # required header signatures
    stone_req = {"TemplateId", "Helm"}
    star_req = {"TemplateId", "Material1"}
    xingyun_req = {"StoneType", "EquipPos"}

    stone_tab = _find_tab_by_name(folder, ["stone.tab", "stone_*.tab"]) or _find_tab_by_headers(folder, stone_req)
    star_tab = _find_tab_by_name(folder, ["starstonematerial.tab", "starstonematerial_*.tab"]) or _find_tab_by_headers(folder, star_req)
    xingyun_tab = _find_tab_by_name(folder, ["starstonematerial_xingyun.tab", "starstonematerial_*xingyun.tab", "xingyun.tab"]) or _find_tab_by_headers(folder, xingyun_req)

    if not stone_tab:
        stone_tab = _find_tab_by_content(folder, "stone")
    if not star_tab:
        star_tab = _find_tab_by_content(folder, "star")
    if not xingyun_tab:
        xingyun_tab = _find_tab_by_content(folder, "xingyun")

    stone_entries = []
    star_entries = []
    xingyun_entries = []

    if stone_tab:
        rows = _parse_tab_file(_read_text(stone_tab))
        for r in rows:
            entry = {k: v for k, v in r.items()}
            stone_entries.append(entry)

    if star_tab:
        rows = _parse_tab_file(_read_text(star_tab))
        for r in rows:
            entry = {k: v for k, v in r.items()}
            star_entries.append(entry)

    if xingyun_tab:
        rows = _parse_tab_file(_read_text(xingyun_tab))
        for r in rows:
            entry = {k: v for k, v in r.items()}
            xingyun_entries.append(entry)

    # Reuse existing assembly logic from load_data
    soulstones = {}
    for entry in stone_entries:
        if not isinstance(entry, dict):
            continue
        try:
            item_id = int(entry.get("TemplateId") or 0)
        except Exception:
            item_id = 0
        if not item_id:
            continue
        level_group = infer_level_group(str(entry.get("Name", "")))
        slot_list = []
        for slot_id, slot_key in SLOT_KEYS.items():
            try:
                value = entry.get(slot_key, 0)
                if value and int(value) > 0:
                    slot_list.append(slot_id)
            except Exception:
                continue
        soulstones[item_id] = {
            "id": item_id,
            "name": entry.get("Name") or f"魂石{item_id}",
            "item_type": "魂石",
            "source_table": stone_tab.name if stone_tab else "",
            "slots": slot_list,
            "slot_names": [SLOT_NAMES[slot_id] for slot_id in slot_list],
            "fight_power": int(entry.get("FightPower") or 0) if entry.get("FightPower") is not None else 0,
            "level_group": level_group,
            "raw": entry,
        }

    star_souls = {}
    for entry in star_entries:
        if not isinstance(entry, dict):
            continue
        try:
            item_id = int(entry.get("TemplateId") or 0)
        except Exception:
            item_id = 0
        if not item_id:
            continue
        materials = []
        for key in ["Material1", "Material2", "Material3", "Material4", "Material5", "Material6"]:
            value = entry.get(key, "")
            if not value:
                continue
            if isinstance(value, str):
                count, item = parse_material(value)
                if count is not None and item is not None:
                    materials.append({"count": count, "item_id": item, "display": f"x{count} 道具ID:{item}"})
        star_souls[item_id] = {
            "id": item_id,
            "name": entry.get("Name") or f"星魂{item_id}",
            "item_type": "星魂",
            "source_table": star_tab.name if star_tab else "",
            "materials": materials,
            "raw": entry,
        }

    xingyun_rules = []
    for entry in xingyun_entries:
        if not isinstance(entry, dict):
            continue
        try:
            stone_type = int(entry.get("StoneType") or 0)
        except Exception:
            stone_type = 0
        try:
            equip_pos = int(entry.get("EquipPos") or 0)
        except Exception:
            equip_pos = 0
        try:
            group = int(entry.get("Group") or 0)
        except (TypeError, ValueError):
            group = 0
        xingyun_rules.append({
            "stone_type": stone_type,
            "group": group,
            "equip_pos": equip_pos,
            "equip_name": SLOT_NAMES.get(equip_pos, "未知"),
            "materials": _build_xingyun_materials(entry),
            "options": [
                entry.get("MaterialOpt1"),
                entry.get("MaterialOpt2"),
                entry.get("MaterialOpt3"),
            ],
        })

    extensions = {}
    extension_fields = [
        {"key": "drop_location", "label": "产出位置", "enabled": False},
        {"key": "drop_rate", "label": "掉率", "enabled": False},
        {"key": "notes", "label": "备注", "enabled": False},
    ]

    level_groups = ["全部"]
    groups = sorted({item["level_group"] for item in soulstones.values() if item.get("level_group") and item["level_group"] != "其他"})
    for group in LEVEL_GROUP_ORDER:
        if group in groups and group not in level_groups:
            level_groups.append(group)
    if any(item["level_group"] == "其他" for item in soulstones.values()):
        level_groups.append("其他")

    source_files = {
        "stone": stone_tab.name if stone_tab else "",
        "star": star_tab.name if star_tab else "",
        "xingyun": xingyun_tab.name if xingyun_tab else "",
    }

    return {
        "soulstones": soulstones,
        "star_souls": star_souls,
        "xingyun_rules": xingyun_rules,
        "extensions": extensions,
        "extension_fields": extension_fields,
        "level_groups": level_groups,
        "source_files": source_files,
    }


def _load_table_entries(path: Path):
    if not path:
        return []
    if not path.exists():
        return []
    if path.suffix.lower() == ".tab":
        return _parse_tab_file(_read_text(path))
    return _parse_lua_table(_read_text(path)).values()


def infer_level_group(name: str) -> str:
    if not name:
        return "其他"
    if "39" in name and "49" not in name:
        return "39级"
    if "49" in name and "39" not in name:
        return "49级"
    return "其他"


def detect_config_type(entry: dict) -> str:
    if not isinstance(entry, dict):
        return "unknown"
    keys = set(entry.keys())
    if any(field in keys for field in ["Helm", "Armor", "Belt", "Weapon", "Boots", "Cuff", "Amulet", "Ring", "Necklace", "Pendant"]):
        return "stone"
    if any(field in keys for field in ["StoneType", "EquipPos", "MaterialOpt1", "MaterialOpt2", "MaterialOpt3"]):
        return "xingyun"
    if any(field in keys for field in ["Material1", "Material2", "Material3", "Material4", "Material5", "Material6"]):
        return "star"
    return "unknown"


def load_data(config_files: dict = None):
    if config_files is None:
        config_files = {}
    extension_path = BASE_DIR / "extensions.json"

    stone_entries = []
    star_entries = []
    xingyun_entries = []
    for path in config_files.values():
        for entry in _load_table_entries(Path(path)):
            config_type = detect_config_type(entry)
            if config_type == "stone":
                stone_entries.append(entry)
            elif config_type == "star":
                star_entries.append(entry)
            elif config_type == "xingyun":
                xingyun_entries.append(entry)

    soulstones = {}
    for entry in stone_entries:
        if not isinstance(entry, dict):
            continue
        item_id = entry.get("TemplateId") or 0
        if not item_id:
            continue
        level_group = infer_level_group(str(entry.get("Name", "")))
        slot_list = []
        for slot_id, slot_key in SLOT_KEYS.items():
            value = entry.get(slot_key, 0)
            try:
                if value and int(value) > 0:
                    slot_list.append(slot_id)
            except (TypeError, ValueError):
                continue
        soulstones[item_id] = {
            "id": item_id,
            "name": entry.get("Name") or f"魂石{item_id}",
            "item_type": "魂石",
            "source_table": Path(config_files.get("stone", "config_stone.lua")).name,
            "slots": slot_list,
            "slot_names": [SLOT_NAMES[slot_id] for slot_id in slot_list],
            "fight_power": entry.get("FightPower", 0),
            "level_group": level_group,
            "raw": entry,
        }

    star_souls = {}
    for entry in star_entries:
        if not isinstance(entry, dict):
            continue
        item_id = entry.get("TemplateId") or 0
        if not item_id:
            continue
        materials = []
        for key in ["Material1", "Material2", "Material3", "Material4", "Material5", "Material6"]:
            value = entry.get(key, "")
            if not value:
                continue
            if isinstance(value, str):
                count, item = parse_material(value)
                if count is not None and item is not None:
                    materials.append({"count": count, "item_id": item, "display": f"x{count} 道具ID:{item}"})
        star_souls[item_id] = {
            "id": item_id,
            "name": entry.get("Name") or f"星魂{item_id}",
            "item_type": "星魂",
            "source_table": "StarStoneMaterial",
            "materials": materials,
            "raw": entry,
        }

    xingyun_rules = []
    for entry in xingyun_entries:
        if not isinstance(entry, dict):
            continue
        xingyun_rules.append({
            "stone_type": entry.get("StoneType", 0),
            "group": entry.get("Group", 0),
            "equip_pos": entry.get("EquipPos", 0),
            "equip_name": SLOT_NAMES.get(entry.get("EquipPos", 0), "未知"),
            "materials": _build_xingyun_materials(entry),
            "options": [
                entry.get("MaterialOpt1"),
                entry.get("MaterialOpt2"),
                entry.get("MaterialOpt3"),
            ],
        })

    extensions = {}
    extension_fields = [
        {"key": "drop_location", "label": "产出位置", "enabled": False},
        {"key": "drop_rate", "label": "掉率", "enabled": False},
        {"key": "notes", "label": "备注", "enabled": False},
    ]

    if extension_path.exists():
        try:
            import json
            with extension_path.open("r", encoding="utf-8") as handle:
                extensions = json.load(handle)
        except Exception:
            extensions = {}

    for item in soulstones.values():
        item.setdefault("extensions", {})
        item["extensions"].update(extensions.get("soulstones", {}).get(str(item["id"]), {}))

    for item in star_souls.values():
        item.setdefault("extensions", {})
        item["extensions"].update(extensions.get("star_souls", {}).get(str(item["id"]), {}))

    level_groups = ["全部"]
    groups = sorted({item["level_group"] for item in soulstones.values() if item.get("level_group") and item["level_group"] != "其他"})
    for group in LEVEL_GROUP_ORDER:
        if group in groups and group not in level_groups:
            level_groups.append(group)
    if any(item["level_group"] == "其他" for item in soulstones.values()):
        level_groups.append("其他")

    return {
        "soulstones": soulstones,
        "star_souls": star_souls,
        "xingyun_rules": xingyun_rules,
        "extensions": extensions,
        "extension_fields": extension_fields,
        "level_groups": level_groups,
    }


def parse_material(material: str):
    if not material:
        return None, None
    match = re.fullmatch(r"(\d+)\|([0-9]+)", str(material).strip())
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))


def _build_xingyun_materials(entry: dict):
    """解析星蕴必需材料（Material1/Material2 为 "数量|道具ID" 格式）。"""
    materials = []
    for key in ["Material1", "Material2"]:
        value = entry.get(key, "")
        if not value:
            continue
        count, item_id = parse_material(value)
        if count is None or item_id is None:
            continue
        materials.append({
            "count": count,
            "item_id": item_id,
            "display": f"x{count} 道具ID:{item_id}",
        })
    return materials


def _item_matches_search(item: dict, lowered: str) -> bool:
    if lowered in str(item.get("name", "")).lower():
        return True
    if lowered == str(item.get("id", "")).lower():
        return True
    raw = item.get("raw") or {}
    for value in raw.values():
        # 仅匹配字段值，不匹配列名，避免 "material" 之类的列名命中所有条目
        if isinstance(value, str) and value and lowered in value.lower():
            return True
        if isinstance(value, (int, float)) and lowered == str(value):
            return True
    return False


def _resolve_material_name(data: dict, item_id):
    if item_id is None:
        return None
    if isinstance(item_id, str) and item_id.isdigit():
        item_id = int(item_id)
    if item_id in data.get("soulstones", {}):
        return data["soulstones"][item_id].get("name")
    if item_id in data.get("star_souls", {}):
        return data["star_souls"][item_id].get("name")
    return None


def query_by_slot(data, slot_id: int, level_group: str = "全部"):
    results = []
    for item in data["soulstones"].values():
        if slot_id not in item["slots"]:
            continue
        if level_group and level_group != "全部" and item.get("level_group") != level_group:
            continue
        results.append(item)
    return sorted(results, key=lambda item: item["id"])


def search_item(data, query: str, level_group: str = "全部", preferred_kind: str = None):
    text = str(query).strip()
    if not text:
        return None

    item_id = int(text) if text.isdigit() else None
    if item_id is not None:
        if preferred_kind == "star_soul":
            if item_id in data["star_souls"]:
                return {"kind": "star_soul", "item": data["star_souls"][item_id]}
            if item_id in data["soulstones"]:
                return {"kind": "soul_stone", "item": data["soulstones"][item_id]}
        else:
            if item_id in data["soulstones"]:
                return {"kind": "soul_stone", "item": data["soulstones"][item_id]}
            if item_id in data["star_souls"]:
                return {"kind": "star_soul", "item": data["star_souls"][item_id]}

    lowered = text.lower()
    if preferred_kind == "star_soul":
        search_order = [("star_souls", "star_soul"), ("soulstones", "soul_stone")]
    else:
        search_order = [("soulstones", "soul_stone"), ("star_souls", "star_soul")]

    for collection_key, kind in search_order:
        for item in data[collection_key].values():
            if _item_matches_search(item, lowered):
                return {"kind": kind, "item": item}
    return None


def query_xingyun_rules(data, slot_id: int):
    results = []
    for rule in data["xingyun_rules"]:
        if rule["equip_pos"] == slot_id:
            results.append(rule)
    return sorted(results, key=lambda rule: rule.get("group") or 0)


def format_item_summary(item: dict):
    return (
        f"{item['id']} {item['name']} | "
        f"类型: {item.get('item_type', '未知')} | "
        f"配置表: {item.get('source_table', '未知')} | "
        f"战力: {item.get('fight_power', 0)}"
    )


def build_report(data, mode: str, slot_id=None, query=None, level_group="全部"):
    if mode == "slot":
        if slot_id is None:
            return "请选择装备部位"
        items = query_by_slot(data, slot_id, level_group)
        if not items:
            suffix = "" if level_group in (None, "", "全部") else f"（{level_group}）"
            return f"{SLOT_NAMES.get(slot_id, '未知部位')}{suffix} 暂无可镶嵌魂石"
        title_suffix = "" if level_group in (None, "", "全部") else f"（{level_group}）"
        lines = [f"{SLOT_NAMES.get(slot_id, '未知部位')}{title_suffix} 可镶嵌魂石："]
        for item in items:
            lines.append(f"- {format_item_summary(item)}")
        return "\n".join(lines)

    if mode == "item":
        if not query:
            return "请输入道具ID或名称"
        result = search_item(data, query)
        if not result:
            return f"未找到匹配项：{query}"
        item = result["item"]
        lines = [
            f"道具ID: {item['id']}",
            f"道具名称: {item['name']}",
            f"道具类型: {item.get('item_type', '未知')}",
            f"配置表: {item.get('source_table', '未知')}",
        ]
        if result["kind"] == "soul_stone":
            slots = ", ".join(item["slot_names"]) or "无"
            lines.append(f"可镶嵌部位: {slots}")
            lines.append(f"战力: {item.get('fight_power', 0)}")
        else:
            lines.append("升级材料：")
            for material in item["materials"]:
                material_name = _resolve_material_name(data, material["item_id"])
                suffix = f" ({material_name})" if material_name else ""
                lines.append(f"- {material['count']}x 道具ID:{material['item_id']}{suffix}")
        ext = item.get("extensions", {})
        if ext:
            lines.append("扩展信息：")
            for key, value in ext.items():
                lines.append(f"- {key}: {value}")
        return "\n".join(lines)

    if mode == "star":
        if not query:
            return "请输入星魂道具ID或名称"
        result = search_item(data, query, preferred_kind="star_soul")
        if not result or result["kind"] != "star_soul":
            return f"未找到星魂条目：{query}"
        item = result["item"]
        lines = [
            f"道具ID: {item['id']}",
            f"道具名称: {item['name']}",
            f"道具类型: {item.get('item_type', '星魂')}",
            f"配置表: {item.get('source_table', 'StarStoneMaterial')}",
            "升级材料：",
        ]
        for material in item["materials"]:
            material_name = _resolve_material_name(data, material["item_id"])
            suffix = f" ({material_name})" if material_name else ""
            lines.append(f"- {material['count']}x 道具ID:{material['item_id']}{suffix}")
        ext = item.get("extensions", {})
        if ext:
            lines.append("扩展信息：")
            for key, value in ext.items():
                lines.append(f"- {key}: {value}")
        return "\n".join(lines)

    if mode == "xingyun":
        if slot_id is None:
            return "请选择部位"
        rules = query_xingyun_rules(data, slot_id)
        if not rules:
            return f"{SLOT_NAMES.get(slot_id, '未知部位')} 暂无星蕴升级"
        lines = [f"{SLOT_NAMES.get(slot_id, '未知部位')} 星蕴升级："]
        for rule in rules:
            group = rule.get("group")
            if group:
                lines.append(f"[组别 {group}]")
            materials_line = []
            for material in rule["materials"]:
                if material["item_id"] is not None:
                    material_name = _resolve_material_name(data, material["item_id"])
                    suffix = f" ({material_name})" if material_name else ""
                    materials_line.append(f"{material['count']}x 道具ID:{material['item_id']}{suffix}")
            lines.append("- 材料：" + "，".join(materials_line))
            if rule["options"]:
                option_texts = []
                for item in rule["options"]:
                    if item in [None, 0]:
                        continue
                    option_name = _resolve_material_name(data, item)
                    suffix = f" ({option_name})" if option_name else ""
                    option_texts.append(f"{item}{suffix}")
                lines.append("- 可选项：" + "，".join(option_texts))
        return "\n".join(lines)

    return "暂未实现此查询"


class QueryApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("魂石 / 星蕴 / 星魂查询工具")
        self.geometry("920x700")
        self.config_paths = {}
        self.data = load_data({})
        self._build_ui()

    def _resolve_config_paths(self, folder: Path):
        directory = folder
        resolved = {}
        for item in directory.rglob("*.lua"):
            if item.is_file():
                for entry in _load_table_entries(item):
                    config_type = detect_config_type(entry)
                    if config_type != "unknown" and config_type not in resolved:
                        resolved[config_type] = item
                        break
        for item in directory.rglob("*.tab"):
            if item.is_file():
                for entry in _load_table_entries(item):
                    config_type = detect_config_type(entry)
                    if config_type != "unknown" and config_type not in resolved:
                        resolved[config_type] = item
                        break
        return resolved

    def _select_config_folder(self):
        folder = filedialog.askdirectory(
            title="选择配置文件夹",
            initialdir=BASE_DIR,
        )
        if not folder:
            return
        selected = Path(folder)
        # 先尝试直接从 .tab 目录加载（优先）
        try:
            tab_data = load_from_tab_folder(selected)
        except Exception:
            tab_data = None

        if tab_data and (tab_data.get("soulstones") or tab_data.get("star_souls") or tab_data.get("xingyun_rules")):
            self.data = tab_data
            # reset config_paths since we're using tab-sourced data
            self.config_paths = {}
            sf = tab_data.get('source_files', {})
            info = f"当前配置目录（.tab）：{selected}"
            files_info = []
            for k in ('stone', 'star', 'xingyun'):
                if sf.get(k):
                    files_info.append(f"{k}:{sf.get(k)}")
            if files_info:
                info += ' (' + ', '.join(files_info) + ')'
            self.file_label.config(text=info)
            self._build_controls()
            return

        # 回退到原来的通过 lua/tab 文件识别并映射到 config_paths 的逻辑
        resolved = self._resolve_config_paths(selected)
        if not resolved:
            messagebox.showwarning("未找到配置表", f"在目录 {selected} 中未找到合适的配置表文件。")
            return
        self.config_paths = resolved
        self.data = load_data(self.config_paths)
        info = f"当前配置目录：{selected}"
        if self.config_paths:
            loaded = ", ".join(f"{k}:{Path(v).name}" for k, v in self.config_paths.items())
            info += f" ({loaded})"
        self.file_label.config(text=info)
        self._build_controls()

    def _build_ui(self):
        title = tk.Label(self, text="魂石 / 星蕴 / 星魂查询工具", font=("Microsoft YaHei", 16, "bold"))
        title.pack(anchor="w", pady=(0, 12))

        info = tk.Label(self, text="选择配置文件后，可按部位查询魂石，按ID或名称查询星魂与星蕴；配置表文件可自行选择。", justify="left", wraplength=780)
        info.pack(anchor="w", pady=(0, 10))

        file_frame = ttk.Frame(self)
        file_frame.pack(fill="x", pady=(0, 8))
        ttk.Button(file_frame, text="选择配置文件夹", command=self._select_config_folder).pack(side="left")
        self.file_label = ttk.Label(file_frame, text=f"当前配置目录：{BASE_DIR}")
        self.file_label.pack(side="left", padx=(12, 0))

        mode_frame = ttk.Frame(self)
        mode_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(mode_frame, text="查询模式：").pack(side="left")
        self.mode_var = tk.StringVar(value=MODE_DISPLAY["slot"])
        self.mode_combo = ttk.Combobox(mode_frame, textvariable=self.mode_var, state="readonly", width=20)
        self.mode_combo["values"] = list(MODE_DISPLAY.values())
        self.mode_combo.pack(side="left", padx=(6, 10))
        self.mode_combo.bind("<<ComboboxSelected>>", self._on_mode_change)

        self.control_frame = ttk.Frame(self)
        self.control_frame.pack(fill="x", pady=(0, 8))
        self._build_controls()

        ttk.Separator(self, orient="horizontal").pack(fill="x", pady=(6, 8))
        ttk.Label(self, text="查询结果：").pack(anchor="w")
        self.result_text = tk.Text(self, height=24, wrap="word", font=("Consolas", 11))
        self.result_text.pack(fill="both", expand=True, pady=(6, 0))

        self._on_mode_change(None)

    def _build_controls(self):
        for widget in self.control_frame.winfo_children():
            widget.destroy()

        mode = MODE_KEY_BY_LABEL.get(self.mode_var.get(), "slot")
        if mode == "slot":
            ttk.Label(self.control_frame, text="装备部位：").pack(side="left")
            self.slot_var = tk.StringVar(value="头盔")
            self.slot_combo = ttk.Combobox(self.control_frame, textvariable=self.slot_var, state="readonly", width=10)
            self.slot_combo["values"] = list(SLOT_NAMES.values())
            self.slot_combo.pack(side="left", padx=(6, 10))
            level_groups = self.data.get("level_groups") or ["全部"]
            ttk.Label(self.control_frame, text="等级：").pack(side="left")
            self.level_var = tk.StringVar(value=level_groups[0])
            self.level_combo = ttk.Combobox(self.control_frame, textvariable=self.level_var, state="readonly", width=8)
            self.level_combo["values"] = level_groups
            self.level_combo.pack(side="left", padx=(6, 10))
            ttk.Button(self.control_frame, text="查询", command=self._run_query).pack(side="left")
        elif mode == "item":
            ttk.Label(self.control_frame, text="道具ID/名称：").pack(side="left")
            self.query_var = tk.StringVar()
            ttk.Entry(self.control_frame, textvariable=self.query_var, width=28).pack(side="left", padx=(6, 10))
            ttk.Button(self.control_frame, text="查询", command=self._run_query).pack(side="left")
        elif mode == "star":
            ttk.Label(self.control_frame, text="星魂ID/名称：").pack(side="left")
            self.query_var = tk.StringVar()
            ttk.Entry(self.control_frame, textvariable=self.query_var, width=28).pack(side="left", padx=(6, 10))
            ttk.Button(self.control_frame, text="查询", command=self._run_query).pack(side="left")
        elif mode == "xingyun":
            ttk.Label(self.control_frame, text="装备部位：").pack(side="left")
            self.slot_var = tk.StringVar(value="头盔")
            self.slot_combo = ttk.Combobox(self.control_frame, textvariable=self.slot_var, state="readonly", width=10)
            self.slot_combo["values"] = list(SLOT_NAMES.values())
            self.slot_combo.pack(side="left", padx=(6, 10))
            ttk.Button(self.control_frame, text="查询", command=self._run_query).pack(side="left")

    def _on_mode_change(self, event):
        self._build_controls()

    def _run_query(self):
        mode_label = self.mode_var.get()
        mode = MODE_KEY_BY_LABEL.get(mode_label, "slot")
        slot_id = None
        query = None
        level_group = "全部"
        if mode in {"slot", "xingyun"}:
            slot_name = self.slot_var.get()
            slot_id = SLOT_NAME_TO_ID.get(slot_name, 0)
        if mode == "slot" and getattr(self, "level_var", None) is not None:
            level_group = self.level_var.get()
        if mode in {"item", "star"}:
            query = self.query_var.get()
        report = build_report(self.data, mode, slot_id=slot_id, query=query, level_group=level_group)
        self.result_text.delete("1.0", tk.END)
        self.result_text.insert(tk.END, report)


def main():
    app = QueryApp()
    app.mainloop()


if __name__ == "__main__":
    main()
