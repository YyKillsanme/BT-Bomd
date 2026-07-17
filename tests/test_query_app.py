"""Unit tests for the non-GUI logic in ``query_app``.

``query_app.py`` bundles the data-loading / parsing / query helpers together
with a Tkinter GUI.  Only the pure helpers are exercised here; the ``QueryApp``
widget and ``main`` entrypoint require a display and are out of scope for unit
tests.
"""

import pytest

import query_app as q


# ---------------------------------------------------------------------------
# _read_text
# ---------------------------------------------------------------------------

def test_read_text_utf8(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("你好 hello", encoding="utf-8")
    assert q._read_text(p) == "你好 hello"


def test_read_text_utf8_sig(tmp_path):
    p = tmp_path / "bom.txt"
    p.write_bytes(b"\xef\xbb\xbfhi")
    assert q._read_text(p) == "hi"


def test_read_text_gbk(tmp_path):
    p = tmp_path / "gbk.txt"
    p.write_bytes("魂石".encode("gbk"))
    # gbk is one of the attempted encodings, so it round-trips.
    assert q._read_text(p) == "魂石"


def test_read_text_falls_back_to_latin1(tmp_path):
    p = tmp_path / "bin.txt"
    # 0xff is not valid utf-8/gbk lead in a way that decodes to the same text,
    # but latin1 always succeeds so a string is always returned.
    p.write_bytes(b"\xff\xfe\x00abc")
    result = q._read_text(p)
    assert isinstance(result, str)


# ---------------------------------------------------------------------------
# _extract_table_block
# ---------------------------------------------------------------------------

def test_extract_table_block_basic():
    text = "prefix Config = { a = 1, b = { c = 2 } } suffix"
    block = q._extract_table_block(text, "Config")
    assert block == "{ a = 1, b = { c = 2 } }"


def test_extract_table_block_ignores_braces_in_long_string():
    text = "T = { name = [[ has } brace ]], x = 1 }"
    block = q._extract_table_block(text, "T")
    assert block.startswith("{")
    assert block.endswith("}")
    assert "has } brace" in block


def test_extract_table_block_missing_marker():
    with pytest.raises(ValueError):
        q._extract_table_block("nothing here", "Missing")


def test_extract_table_block_missing_open_brace():
    with pytest.raises(ValueError):
        q._extract_table_block("Config = no brace", "Config")


def test_extract_table_block_unbalanced():
    with pytest.raises(ValueError):
        q._extract_table_block("Config = { a = 1", "Config")


# ---------------------------------------------------------------------------
# _parse_lua_table
# ---------------------------------------------------------------------------

def test_parse_lua_table_keyed_entries():
    text = """
    local tb = {
        [201] = {
            TemplateId = 201,
            Name = [[石片]],
            Helm = 0,
            FightPower = 12,
        },
        [230] = {
            TemplateId = 230,
            Name = "石1",
            Helm = 1,
        },
    }
    """
    parsed = q._parse_lua_table(text)
    # A spurious empty entry keyed 0 is produced for the opening brace of a
    # ``local x = { ... }`` table; the real keyed rows are what matter.
    assert {201, 230}.issubset(parsed.keys())
    assert parsed[201]["TemplateId"] == 201
    assert parsed[201]["Name"] == "石片"
    assert parsed[201]["FightPower"] == 12
    assert parsed[230]["Name"] == "石1"


def test_parse_lua_table_handles_return_and_local_prefix():
    text = "return {\n[1] = {\nName = 'x',\n},\n}"
    parsed = q._parse_lua_table(text)
    assert parsed[1]["Name"] == "x"


def test_parse_lua_table_negative_int_and_single_quotes():
    text = "local t = {\n[5] = {\nValue = -7,\nLabel = 'hi',\n},\n}"
    parsed = q._parse_lua_table(text)
    assert parsed[5]["Value"] == -7
    assert parsed[5]["Label"] == "hi"


def test_parse_lua_table_array_style_entries():
    text = "local t = {\n{\nStoneType = 1,\nEquipPos = 4,\n},\n{\nStoneType = 2,\nEquipPos = 0,\n},\n}"
    parsed = q._parse_lua_table(text)
    values = list(parsed.values())
    stone_types = {v.get("StoneType") for v in values if v}
    assert {1, 2}.issubset(stone_types)


# ---------------------------------------------------------------------------
# _parse_tab_file
# ---------------------------------------------------------------------------

def test_parse_tab_file_basic():
    text = "TemplateId\tName\tHelm\n201\t石片\t0\n230\t石1\t1\n"
    rows = q._parse_tab_file(text)
    assert len(rows) == 2
    assert rows[0] == {"TemplateId": 201, "Name": "石片", "Helm": 0}
    assert rows[1]["Helm"] == 1


def test_parse_tab_file_short_rows_pad_missing_columns():
    text = "A\tB\tC\n1\t2\n"
    rows = q._parse_tab_file(text)
    assert rows[0] == {"A": 1, "B": 2, "C": ""}


def test_parse_tab_file_empty():
    assert q._parse_tab_file("") == []
    assert q._parse_tab_file("   \n  ") == []


# ---------------------------------------------------------------------------
# _find_tab_by_* helpers
# ---------------------------------------------------------------------------

def _write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def test_find_tab_by_headers(tmp_path):
    _write(tmp_path / "stone.tab", "TemplateId\tHelm\n1\t0\n")
    _write(tmp_path / "other.tab", "Foo\tBar\n1\t2\n")
    found = q._find_tab_by_headers(tmp_path, {"TemplateId", "Helm"})
    assert found is not None
    assert found.name == "stone.tab"


def test_find_tab_by_headers_none(tmp_path):
    _write(tmp_path / "x.tab", "Foo\tBar\n1\t2\n")
    assert q._find_tab_by_headers(tmp_path, {"TemplateId", "Helm"}) is None


def test_find_tab_by_name_glob(tmp_path):
    _write(tmp_path / "stone_v2.tab", "TemplateId\n1\n")
    found = q._find_tab_by_name(tmp_path, ["stone.tab", "stone_*.tab"])
    assert found.name == "stone_v2.tab"


def test_find_tab_by_name_none(tmp_path):
    _write(tmp_path / "nomatch.tab", "A\n1\n")
    assert q._find_tab_by_name(tmp_path, ["stone.tab"]) is None


def test_find_tab_by_content(tmp_path):
    _write(tmp_path / "mystery.tab", "TemplateId\tHelm\n5\t1\n")
    found = q._find_tab_by_content(tmp_path, "stone")
    assert found is not None
    assert found.name == "mystery.tab"


# ---------------------------------------------------------------------------
# infer_level_group
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "name,expected",
    [
        ("39级魂石", "39级"),
        ("49级魂石", "49级"),
        ("普通魂石", "其他"),
        ("", "其他"),
        ("39和49混合", "其他"),
    ],
)
def test_infer_level_group(name, expected):
    assert q.infer_level_group(name) == expected


# ---------------------------------------------------------------------------
# detect_config_type
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "entry,expected",
    [
        ({"Helm": 1}, "stone"),
        ({"Armor": 0, "Weapon": 1}, "stone"),
        ({"StoneType": 1, "EquipPos": 0}, "xingyun"),
        ({"MaterialOpt1": 5}, "xingyun"),
        ({"Material1": "1|2"}, "star"),
        ({"Foo": 1}, "unknown"),
        ("not a dict", "unknown"),
    ],
)
def test_detect_config_type(entry, expected):
    assert q.detect_config_type(entry) == expected


# ---------------------------------------------------------------------------
# parse_material
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("3|15230", (3, 15230)),
        ("1|2", (1, 2)),
        ("", (None, None)),
        ("abc", (None, None)),
        ("3|", (None, None)),
        ("3|15|9", (None, None)),
    ],
)
def test_parse_material(raw, expected):
    assert q.parse_material(raw) == expected


# ---------------------------------------------------------------------------
# _load_table_entries
# ---------------------------------------------------------------------------

def test_load_table_entries_empty_path():
    assert q._load_table_entries(None) == []


def test_load_table_entries_missing_file(tmp_path):
    assert q._load_table_entries(tmp_path / "nope.lua") == []


def test_load_table_entries_tab(tmp_path):
    p = _write(tmp_path / "d.tab", "TemplateId\tName\n1\tX\n")
    rows = q._load_table_entries(p)
    assert list(rows) == [{"TemplateId": 1, "Name": "X"}]


def test_load_table_entries_lua(tmp_path):
    p = _write(tmp_path / "d.lua", "local t = {\n[1] = {\nName = 'X',\n},\n}")
    entries = [e for e in q._load_table_entries(p) if e]
    assert entries[0]["Name"] == "X"


# ---------------------------------------------------------------------------
# Fixtures / builders for the higher-level query helpers
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_data():
    return {
        "soulstones": {
            201: {
                "id": 201,
                "name": "头盔魂石",
                "item_type": "魂石",
                "source_table": "config_stone.lua",
                "slots": [0, 1],
                "slot_names": ["头盔", "衣服"],
                "fight_power": 100,
                "level_group": "39级",
                "raw": {"TemplateId": 201, "Name": "头盔魂石"},
                "extensions": {},
            },
            202: {
                "id": 202,
                "name": "武器魂石",
                "item_type": "魂石",
                "source_table": "config_stone.lua",
                "slots": [3],
                "slot_names": ["武器"],
                "fight_power": 200,
                "level_group": "49级",
                "raw": {"TemplateId": 202},
                "extensions": {"drop_location": "副本"},
            },
        },
        "star_souls": {
            301: {
                "id": 301,
                "name": "星魂A",
                "item_type": "星魂",
                "source_table": "StarStoneMaterial",
                "materials": [
                    {"count": 2, "item_id": 201, "display": "x2 道具ID:201"},
                    {"count": 1, "item_id": 999, "display": "x1 道具ID:999"},
                ],
                "raw": {"TemplateId": 301},
                "extensions": {},
            },
        },
        "xingyun_rules": [
            {
                "stone_type": 1,
                "equip_pos": 0,
                "equip_name": "头盔",
                "materials": [
                    {"count": 1, "item_id": 201},
                    {"count": 1, "item_id": None},
                ],
                "options": [301, 0, None],
            },
        ],
    }


# ---------------------------------------------------------------------------
# _item_matches_search
# ---------------------------------------------------------------------------

def test_item_matches_search_by_name(sample_data):
    item = sample_data["soulstones"][201]
    assert q._item_matches_search(item, "头盔") is True


def test_item_matches_search_by_id(sample_data):
    item = sample_data["soulstones"][201]
    assert q._item_matches_search(item, "201") is True


def test_item_matches_search_by_raw_value(sample_data):
    item = sample_data["soulstones"][201]
    # raw contains Name = 头盔魂石
    assert q._item_matches_search(item, "魂石") is True


def test_item_matches_search_no_match(sample_data):
    item = sample_data["soulstones"][201]
    assert q._item_matches_search(item, "不存在xyz") is False


# ---------------------------------------------------------------------------
# _resolve_material_name
# ---------------------------------------------------------------------------

def test_resolve_material_name_soulstone(sample_data):
    assert q._resolve_material_name(sample_data, 201) == "头盔魂石"


def test_resolve_material_name_star_soul(sample_data):
    assert q._resolve_material_name(sample_data, 301) == "星魂A"


def test_resolve_material_name_string_id(sample_data):
    assert q._resolve_material_name(sample_data, "201") == "头盔魂石"


def test_resolve_material_name_none(sample_data):
    assert q._resolve_material_name(sample_data, None) is None


def test_resolve_material_name_unknown(sample_data):
    assert q._resolve_material_name(sample_data, 424242) is None


# ---------------------------------------------------------------------------
# query_by_slot
# ---------------------------------------------------------------------------

def test_query_by_slot_returns_matching_sorted(sample_data):
    results = q.query_by_slot(sample_data, 0)
    assert [r["id"] for r in results] == [201]


def test_query_by_slot_multiple(sample_data):
    # slot 3 -> only 202
    assert [r["id"] for r in q.query_by_slot(sample_data, 3)] == [202]


def test_query_by_slot_empty(sample_data):
    assert q.query_by_slot(sample_data, 9) == []


# ---------------------------------------------------------------------------
# query_xingyun_rules
# ---------------------------------------------------------------------------

def test_query_xingyun_rules_match(sample_data):
    rules = q.query_xingyun_rules(sample_data, 0)
    assert len(rules) == 1
    assert rules[0]["equip_pos"] == 0


def test_query_xingyun_rules_no_match(sample_data):
    assert q.query_xingyun_rules(sample_data, 5) == []


# ---------------------------------------------------------------------------
# search_item
# ---------------------------------------------------------------------------

def test_search_item_empty_query(sample_data):
    assert q.search_item(sample_data, "   ") is None


def test_search_item_by_id_soulstone(sample_data):
    result = q.search_item(sample_data, "201")
    assert result["kind"] == "soul_stone"
    assert result["item"]["id"] == 201


def test_search_item_by_id_star_soul(sample_data):
    result = q.search_item(sample_data, "301")
    assert result["kind"] == "star_soul"


def test_search_item_prefers_star_soul(sample_data):
    result = q.search_item(sample_data, "301", preferred_kind="star_soul")
    assert result["kind"] == "star_soul"


def test_search_item_preferred_star_falls_back_to_soulstone(sample_data):
    result = q.search_item(sample_data, "201", preferred_kind="star_soul")
    assert result["kind"] == "soul_stone"


def test_search_item_by_name(sample_data):
    result = q.search_item(sample_data, "武器魂石")
    assert result["item"]["id"] == 202


def test_search_item_not_found(sample_data):
    assert q.search_item(sample_data, "无此道具zzz") is None


# ---------------------------------------------------------------------------
# format_item_summary
# ---------------------------------------------------------------------------

def test_format_item_summary(sample_data):
    summary = q.format_item_summary(sample_data["soulstones"][201])
    assert "201" in summary
    assert "头盔魂石" in summary
    assert "魂石" in summary
    assert "100" in summary


# ---------------------------------------------------------------------------
# build_report
# ---------------------------------------------------------------------------

def test_build_report_slot_missing_id(sample_data):
    assert q.build_report(sample_data, "slot", slot_id=None) == "请选择装备部位"


def test_build_report_slot_with_results(sample_data):
    report = q.build_report(sample_data, "slot", slot_id=0)
    assert "头盔" in report
    assert "头盔魂石" in report


def test_build_report_slot_no_results(sample_data):
    report = q.build_report(sample_data, "slot", slot_id=9)
    assert "暂无可镶嵌魂石" in report


def test_build_report_item_missing_query(sample_data):
    assert q.build_report(sample_data, "item", query="") == "请输入道具ID或名称"


def test_build_report_item_not_found(sample_data):
    report = q.build_report(sample_data, "item", query="zzz不存在")
    assert "未找到匹配项" in report


def test_build_report_item_soulstone(sample_data):
    report = q.build_report(sample_data, "item", query="201")
    assert "可镶嵌部位" in report
    assert "头盔" in report


def test_build_report_item_soulstone_with_extensions(sample_data):
    report = q.build_report(sample_data, "item", query="202")
    assert "扩展信息" in report
    assert "副本" in report


def test_build_report_item_star_soul(sample_data):
    report = q.build_report(sample_data, "item", query="301")
    assert "升级材料" in report
    # material 201 resolves to a soulstone name
    assert "头盔魂石" in report


def test_build_report_star_missing_query(sample_data):
    assert q.build_report(sample_data, "star", query="") == "请输入星魂道具ID或名称"


def test_build_report_star_not_found(sample_data):
    report = q.build_report(sample_data, "star", query="201")
    # 201 is a soulstone, not a star soul, so preferred_kind filtering rejects it
    assert "未找到星魂条目" in report


def test_build_report_star_found(sample_data):
    report = q.build_report(sample_data, "star", query="301")
    assert "升级材料" in report
    assert "星魂A" in report


def test_build_report_xingyun_missing_slot(sample_data):
    assert q.build_report(sample_data, "xingyun", slot_id=None) == "请选择部位"


def test_build_report_xingyun_no_rules(sample_data):
    report = q.build_report(sample_data, "xingyun", slot_id=5)
    assert "暂无星蕴升级" in report


def test_build_report_xingyun_with_rules(sample_data):
    report = q.build_report(sample_data, "xingyun", slot_id=0)
    assert "星蕴升级" in report
    assert "材料" in report
    # option 301 resolves to star soul name and 0/None options are skipped
    assert "星魂A" in report


def test_build_report_unknown_mode(sample_data):
    assert q.build_report(sample_data, "nope") == "暂未实现此查询"


# ---------------------------------------------------------------------------
# load_data (integration with synthetic lua files)
# ---------------------------------------------------------------------------

def test_load_data_empty_config():
    data = q.load_data({})
    assert data["soulstones"] == {}
    assert data["star_souls"] == {}
    assert data["xingyun_rules"] == []
    assert data["level_groups"] == ["全部"]


def test_load_data_from_lua_files(tmp_path):
    stone = _write(
        tmp_path / "stone.lua",
        "local t = {\n[201] = {\nTemplateId = 201,\nName = [[39级头盔石]],\nHelm = 1,\nArmor = 0,\nFightPower = 50,\n},\n}",
    )
    star = _write(
        tmp_path / "star.lua",
        "local t = {\n[301] = {\nTemplateId = 301,\nName = [[星魂]],\nMaterial1 = [[2|201]],\n},\n}",
    )
    xingyun = _write(
        tmp_path / "xingyun.lua",
        "local t = {\n{\nStoneType = 1,\nEquipPos = 0,\nMaterial1 = [[1|201]],\nMaterialOpt1 = 301,\n},\n}",
    )
    data = q.load_data({"stone": str(stone), "star": str(star), "xingyun": str(xingyun)})

    assert 201 in data["soulstones"]
    stone_item = data["soulstones"][201]
    assert stone_item["slots"] == [0]  # Helm only
    assert stone_item["slot_names"] == ["头盔"]
    assert stone_item["level_group"] == "39级"

    assert 301 in data["star_souls"]
    assert data["star_souls"][301]["materials"][0]["item_id"] == 201

    assert len(data["xingyun_rules"]) == 1
    assert data["xingyun_rules"][0]["equip_name"] == "头盔"
    assert "39级" in data["level_groups"]


def test_load_data_reads_extensions(tmp_path, monkeypatch):
    stone = _write(
        tmp_path / "stone.lua",
        "local t = {\n[201] = {\nTemplateId = 201,\nName = [[石]],\nHelm = 1,\n},\n}",
    )
    ext = tmp_path / "extensions.json"
    ext.write_text(
        '{"soulstones": {"201": {"drop_location": "秘境"}}}', encoding="utf-8"
    )
    monkeypatch.setattr(q, "BASE_DIR", tmp_path)
    data = q.load_data({"stone": str(stone)})
    assert data["soulstones"][201]["extensions"]["drop_location"] == "秘境"


# ---------------------------------------------------------------------------
# load_from_tab_folder (integration with synthetic tab files)
# ---------------------------------------------------------------------------

def test_load_from_tab_folder(tmp_path):
    _write(
        tmp_path / "stone.tab",
        "TemplateId\tName\tHelm\tArmor\tFightPower\n201\t39级石\t1\t0\t80\n",
    )
    _write(
        tmp_path / "starstonematerial.tab",
        "TemplateId\tName\tMaterial1\n301\t星魂\t2|201\n",
    )
    _write(
        tmp_path / "xingyun.tab",
        "StoneType\tEquipPos\tMaterial1\tMaterial2\tMaterialOpt1\n1\t0\t1|201\t1|999\t301\n",
    )
    data = q.load_from_tab_folder(tmp_path)

    assert 201 in data["soulstones"]
    assert data["soulstones"][201]["slots"] == [0]
    assert data["soulstones"][201]["level_group"] == "39级"

    assert 301 in data["star_souls"]
    assert data["star_souls"][301]["materials"][0] == {
        "count": 2,
        "item_id": 201,
        "display": "x2 道具ID:201",
    }

    assert len(data["xingyun_rules"]) == 1
    rule = data["xingyun_rules"][0]
    assert rule["equip_pos"] == 0
    assert rule["equip_name"] == "头盔"

    assert data["source_files"]["stone"] == "stone.tab"


def test_load_from_tab_folder_by_header_matching(tmp_path):
    # Non-standard filenames -> matched via header signatures.
    _write(tmp_path / "aaa.tab", "TemplateId\tHelm\n201\t1\n")
    _write(tmp_path / "bbb.tab", "TemplateId\tMaterial1\n301\t1|201\n")
    data = q.load_from_tab_folder(tmp_path)
    assert 201 in data["soulstones"]
    assert 301 in data["star_souls"]
