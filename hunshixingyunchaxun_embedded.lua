#!/usr/bin/env lua
-- 魂石、星蕴、星魂查询程序（内置配置版本）
-- 功能：
-- 1. 查询装备部位可镶嵌的魂石
-- 2. 查询星魂、星蕴升级所需材料
-- 
-- 使用方法：
--   hunshixingyunchaxun_embedded.exe [命令] [参数]
-- 
-- 命令：
--   equip <部位ID>        - 查询装备部位可镶嵌的魂石
--   star <道具ID>         - 查询星魂升级材料
--   xingyun <部位ID> <组别> - 查询星蕴升级材料
--   liststar              - 列出所有星魂道具
--   update                - 更新配置数据
--   help                  - 显示帮助信息

-- 装备部位名称映射
local tbEquipPosName = {
    [0] = "头盔",
    [1] = "衣服",
    [2] = "腰带",
    [3] = "武器",
    [4] = "鞋子",
    [5] = "护腕",
    [6] = "护身符",
    [7] = "戒指",
    [8] = "项链",
    [9] = "玉佩",
}

-- 装备部位英文名映射（对应Stone.tab中的列名）
local tbEquipPosEnName = {
    [0] = "Helm",
    [1] = "Armor",
    [2] = "Belt",
    [3] = "Weapon",
    [4] = "Boots",
    [5] = "Cuff",
    [6] = "Amulet",
    [7] = "Ring",
    [8] = "Necklace",
    [9] = "Pendant",
}

-- 配置文件路径（用于更新）
local CONFIG_SOURCE_PATH = "g:\\FT-product\\Setting\\Item\\Other\\"
local CONFIG_OUTPUT_PATH = ".\\"

-- 加载内置配置
local tbStoneConfig = nil
local tbStarStoneMaterialConfig = nil
local tbStarStoneMaterialXingYunConfig = nil

-- 尝试加载配置文件
local function LoadEmbeddedConfig()
    local function dofile_safe(szPath)
        local file = io.open(szPath, "r")
        if not file then
            print("警告：无法打开配置文件 " .. szPath)
            return nil
        end
        local content = file:read("*a")
        file:close()
        -- 配置文件仅为纯数据表，使用空白沙箱环境加载，
        -- 避免被篡改的配置文件执行任意代码（如 os.execute / io）。
        local fn, szLoadErr
        if loadstring then
            -- Lua 5.1 / LuaJIT：编译后用 setfenv 限制环境
            fn, szLoadErr = loadstring(content, szPath)
            if fn and setfenv then
                setfenv(fn, {})
            end
        elseif load then
            -- Lua 5.2+：指定文本模式与空环境
            fn, szLoadErr = load(content, szPath, "t", {})
        end
        if not fn then
            print("警告：解析配置文件失败 " .. szPath .. "：" .. tostring(szLoadErr))
            return nil
        end
        local bOk, tbResult = pcall(fn)
        if not bOk then
            print("警告：执行配置文件出错 " .. szPath .. "：" .. tostring(tbResult))
            return nil
        end
        return tbResult
    end

    tbStoneConfig = dofile_safe(CONFIG_OUTPUT_PATH .. "config_stone.lua")
    tbStarStoneMaterialConfig = dofile_safe(CONFIG_OUTPUT_PATH .. "config_starstone.lua")
    tbStarStoneMaterialXingYunConfig = dofile_safe(CONFIG_OUTPUT_PATH .. "config_xingyun.lua")

    if not tbStoneConfig or not tbStarStoneMaterialConfig or not tbStarStoneMaterialXingYunConfig then
        print("警告：配置文件加载失败，请使用 update 命令更新配置")
        return false
    end
    return true
end

-- 读取tab文件（用于更新配置）
local function ReadTabFile(szFilePath)
    local file = io.open(szFilePath, "r")
    if not file then
        print("错误：无法打开文件 " .. szFilePath)
        return nil
    end

    local szHeader = file:read("*l")
    if not szHeader then
        file:close()
        return nil
    end

    -- 解析表头
    local tbHeaders = {}
    for szCol in string.gmatch(szHeader, "[^\t]+") do
        table.insert(tbHeaders, szCol)
    end

    -- 读取数据行
    local tbResult = {}
    for szLine in file:lines() do
        if szLine and szLine ~= "" then
            local tbValues = {}
            local nIndex = 1
            for szValue in string.gmatch(szLine, "[^\t]+") do
                tbValues[nIndex] = szValue
                nIndex = nIndex + 1
            end

            local tbRow = {}
            for i, szCol in ipairs(tbHeaders) do
                local szValue = tbValues[i] or ""
                local nValue = tonumber(szValue)
                tbRow[szCol] = nValue or szValue
            end
            table.insert(tbResult, tbRow)
        end
    end

    file:close()
    return tbResult
end

-- 更新配置
local function UpdateConfig()
    print("========== 开始更新配置 ==========")
    print("配置源路径: " .. CONFIG_SOURCE_PATH)
    print("配置输出路径: " .. CONFIG_OUTPUT_PATH)
    print("")

    -- 生成Stone配置
    print("正在生成Stone配置...")
    local tbData = ReadTabFile(CONFIG_SOURCE_PATH .. "Stone.tab")
    if not tbData then
        print("错误：无法读取Stone.tab")
        return false
    end

    local file = io.open(CONFIG_OUTPUT_PATH .. "config_stone.lua", "w")
    if not file then
        print("错误：无法创建config_stone.lua")
        return false
    end

    file:write("-- Stone配置数据（自动生成）\n")
    file:write("-- 生成时间: " .. os.date("%Y-%m-%d %H:%M:%S") .. "\n\n")
    file:write("local tbStoneConfig = {\n")

    for _, tbRow in ipairs(tbData) do
        file:write(string.format("    [%d] = {\n", tonumber(tbRow.TemplateId) or 0))
        file:write(string.format("        TemplateId = %d,\n", tonumber(tbRow.TemplateId) or 0))
        file:write(string.format("        NextTemplateId = %d,\n", tonumber(tbRow.NextTemplateId) or 0))
        file:write(string.format("        Name = [[%s]],\n", tbRow.Name or ""))
        file:write(string.format("        Weapon = %d,\n", tonumber(tbRow.Weapon) or 0))
        file:write(string.format("        Helm = %d,\n", tonumber(tbRow.Helm) or 0))
        file:write(string.format("        Cuff = %d,\n", tonumber(tbRow.Cuff) or 0))
        file:write(string.format("        Armor = %d,\n", tonumber(tbRow.Armor) or 0))
        file:write(string.format("        Belt = %d,\n", tonumber(tbRow.Belt) or 0))
        file:write(string.format("        Boots = %d,\n", tonumber(tbRow.Boots) or 0))
        file:write(string.format("        Necklace = %d,\n", tonumber(tbRow.Necklace) or 0))
        file:write(string.format("        Ring = %d,\n", tonumber(tbRow.Ring) or 0))
        file:write(string.format("        Pendant = %d,\n", tonumber(tbRow.Pendant) or 0))
        file:write(string.format("        Amulet = %d,\n", tonumber(tbRow.Amulet) or 0))
        file:write(string.format("        EquipSeasonFirst = %d,\n", tonumber(tbRow.EquipSeasonFirst) or 0))
        file:write(string.format("        EquipSeasonSecond = %d,\n", tonumber(tbRow.EquipSeasonSecond) or 0))
        file:write(string.format("        EquipSeasonThird = %d,\n", tonumber(tbRow.EquipSeasonThird) or 0))
        file:write(string.format("        EquipSeasonFourth = %d,\n", tonumber(tbRow.EquipSeasonFourth) or 0))
        file:write(string.format("        EquipSeasonFifth = %d,\n", tonumber(tbRow.EquipSeasonFifth) or 0))
        file:write(string.format("        FightPower = %d,\n", tonumber(tbRow.FightPower) or 0))
        file:write(string.format("        AttribType1 = [[%s]],\n", tbRow.AttribType1 or ""))
        file:write(string.format("        Value11 = %s,\n", tonumber(tbRow.Value11) or 0))
        file:write(string.format("        Value21 = %s,\n", tonumber(tbRow.Value21) or 0))
        file:write(string.format("        Value31 = %s,\n", tonumber(tbRow.Value31) or 0))
        file:write(string.format("        AttribType2 = [[%s]],\n", tbRow.AttribType2 or ""))
        file:write(string.format("        Value12 = %s,\n", tonumber(tbRow.Value12) or 0))
        file:write(string.format("        Value22 = %s,\n", tonumber(tbRow.Value22) or 0))
        file:write(string.format("        Value32 = %s,\n", tonumber(tbRow.Value32) or 0))
        file:write(string.format("        AttribType3 = [[%s]],\n", tbRow.AttribType3 or ""))
        file:write(string.format("        Value13 = %s,\n", tonumber(tbRow.Value13) or 0))
        file:write(string.format("        Value23 = %s,\n", tonumber(tbRow.Value23) or 0))
        file:write(string.format("        Value33 = %s,\n", tonumber(tbRow.Value33) or 0))
        file:write(string.format("        InsetType = %d,\n", tonumber(tbRow.InsetType) or 0))
        file:write("    },\n")
    end

    file:write("}\n\nreturn tbStoneConfig\n")
    file:close()
    print("Stone配置生成完成，共 " .. #tbData .. " 条记录")

    -- 生成StarStoneMaterial配置
    print("正在生成StarStoneMaterial配置...")
    tbData = ReadTabFile(CONFIG_SOURCE_PATH .. "StarStoneMaterial.tab")
    if not tbData then
        print("错误：无法读取StarStoneMaterial.tab")
        return false
    end

    file = io.open(CONFIG_OUTPUT_PATH .. "config_starstone.lua", "w")
    if not file then
        print("错误：无法创建config_starstone.lua")
        return false
    end

    file:write("-- StarStoneMaterial配置数据（自动生成）\n")
    file:write("-- 生成时间: " .. os.date("%Y-%m-%d %H:%M:%S") .. "\n\n")
    file:write("local tbStarStoneMaterialConfig = {\n")

    for _, tbRow in ipairs(tbData) do
        file:write(string.format("    [%d] = {\n", tonumber(tbRow.TemplateId) or 0))
        file:write(string.format("        TemplateId = %d,\n", tonumber(tbRow.TemplateId) or 0))
        file:write(string.format("        Name = [[%s]],\n", tbRow.Name or ""))
        file:write(string.format("        Material1 = [[%s]],\n", tbRow.Material1 or ""))
        file:write(string.format("        Material2 = [[%s]],\n", tbRow.Material2 or ""))
        file:write(string.format("        Material3 = [[%s]],\n", tbRow.Material3 or ""))
        file:write(string.format("        Material4 = [[%s]],\n", tbRow.Material4 or ""))
        file:write(string.format("        Material5 = [[%s]],\n", tbRow.Material5 or ""))
        file:write(string.format("        Material6 = [[%s]],\n", tbRow.Material6 or ""))
        file:write("    },\n")
    end

    file:write("}\n\nreturn tbStarStoneMaterialConfig\n")
    file:close()
    print("StarStoneMaterial配置生成完成，共 " .. #tbData .. " 条记录")

    -- 生成StarStoneMaterial_XingYun配置
    print("正在生成StarStoneMaterial_XingYun配置...")
    tbData = ReadTabFile(CONFIG_SOURCE_PATH .. "StarStoneMaterial_XingYun.tab")
    if not tbData then
        print("错误：无法读取StarStoneMaterial_XingYun.tab")
        return false
    end

    file = io.open(CONFIG_OUTPUT_PATH .. "config_xingyun.lua", "w")
    if not file then
        print("错误：无法创建config_xingyun.lua")
        return false
    end

    file:write("-- StarStoneMaterial_XingYun配置数据（自动生成）\n")
    file:write("-- 生成时间: " .. os.date("%Y-%m-%d %H:%M:%S") .. "\n\n")
    file:write("local tbStarStoneMaterialXingYunConfig = {\n")

    for _, tbRow in ipairs(tbData) do
        file:write("    {\n")
        file:write(string.format("        StoneType = %d,\n", tonumber(tbRow.StoneType) or 0))
        file:write(string.format("        Group = %d,\n", tonumber(tbRow.Group) or 0))
        file:write(string.format("        EquipPos = %d,\n", tonumber(tbRow.EquipPos) or 0))
        file:write(string.format("        Material1 = [[%s]],\n", tbRow.Material1 or ""))
        file:write(string.format("        Material2 = [[%s]],\n", tbRow.Material2 or ""))
        file:write(string.format("        OptCount = %d,\n", tonumber(tbRow.OptCount) or 0))
        file:write(string.format("        MaterialOpt1 = %d,\n", tonumber(tbRow.MaterialOpt1) or 0))
        file:write(string.format("        MaterialOpt2 = %d,\n", tonumber(tbRow.MaterialOpt2) or 0))
        file:write(string.format("        MaterialOpt3 = %d,\n", tonumber(tbRow.MaterialOpt3) or 0))
        file:write("    },\n")
    end

    file:write("}\n\nreturn tbStarStoneMaterialXingYunConfig\n")
    file:close()
    print("StarStoneMaterial_XingYun配置生成完成，共 " .. #tbData .. " 条记录")

    print("")
    print("========== 配置更新完成 ==========")
    print("请重新加载配置以使用新数据")
    return true
end

-- 解析材料字符串 "数量|道具ID"
local function ParseMaterial(szMaterial)
    if not szMaterial or szMaterial == "" then
        return nil
    end
    local nCount, nItemId = string.match(szMaterial, "(%d+)|(%d+)")
    if nCount and nItemId then
        return tonumber(nCount), tonumber(nItemId)
    end
    return nil
end

-- 获取道具名称（简化版，仅返回ID）
local function GetItemName(nItemId)
    return string.format("道具ID:%d", nItemId)
end

-- 查询指定装备部位可镶嵌的魂石
local function QueryEquipCanInsetStones(nEquipPos)
    if not tbEquipPosName[nEquipPos] then
        print("错误：无效的装备部位ID:", nEquipPos)
        print("可用的装备部位ID:")
        for nPos, szName in pairs(tbEquipPosName) do
            print(string.format("  %d - %s", nPos, szName))
        end
        return
    end

    if not tbStoneConfig then
        print("错误：配置未加载，请使用 update 命令更新配置")
        return
    end

    local szEquipPosName = tbEquipPosName[nEquipPos]
    local szEquipPosEnName = tbEquipPosEnName[nEquipPos]

    print(string.format("========== %s 可镶嵌的魂石 ==========", szEquipPosName))

    local tbCanInset = {}
    for nTemplateId, tbInfo in pairs(tbStoneConfig) do
        if tbInfo[szEquipPosEnName] == 1 then
            table.insert(tbCanInset, tbInfo)
        end
    end

    if #tbCanInset == 0 then
        print("该部位无可镶嵌的魂石")
        return
    end

    -- 按TemplateId排序
    table.sort(tbCanInset, function(a, b)
        return a.TemplateId < b.TemplateId
    end)

    for _, tbInfo in ipairs(tbCanInset) do
        print(string.format("【%s】ID:%d - %s 战力:%d", 
            "魂石", tbInfo.TemplateId, tbInfo.Name, tbInfo.FightPower))

        -- 显示属性
        if tbInfo.AttribType1 and tbInfo.AttribType1 ~= "" then
            print(string.format("  属性1: %s (%s, %s, %s)", 
                tbInfo.AttribType1, tbInfo.Value11, tbInfo.Value21, tbInfo.Value31))
        end
        if tbInfo.AttribType2 and tbInfo.AttribType2 ~= "" then
            print(string.format("  属性2: %s (%s, %s, %s)", 
                tbInfo.AttribType2, tbInfo.Value12, tbInfo.Value22, tbInfo.Value32))
        end
        if tbInfo.AttribType3 and tbInfo.AttribType3 ~= "" then
            print(string.format("  属性3: %s (%s, %s, %s)", 
                tbInfo.AttribType3, tbInfo.Value13, tbInfo.Value23, tbInfo.Value33))
        end
    end

    print(string.format("========== 共找到 %d 种魂石 ==========", #tbCanInset))
end

-- 查询星魂升级所需材料
local function QueryStarStoneUpgrade(nTemplateId)
    if not tbStarStoneMaterialConfig then
        print("错误：配置未加载，请使用 update 命令更新配置")
        return
    end

    local tbInfo = tbStarStoneMaterialConfig[nTemplateId]

    if not tbInfo then
        print("错误：未找到该星魂道具ID:", nTemplateId)
        print("请检查道具ID是否正确")
        return
    end

    print(string.format("========== %s (ID:%d) 升级材料 ==========", tbInfo.Name, nTemplateId))

    local tbMaterials = {
        "Material1", "Material2", "Material3", "Material4", "Material5", "Material6"
    }

    for _, szMaterialKey in ipairs(tbMaterials) do
        local szMaterial = tbInfo[szMaterialKey]
        local nCount, nItemId = ParseMaterial(szMaterial)
        if nCount and nItemId then
            local szItemName = GetItemName(nItemId)
            print(string.format("  %s x%d", szItemName, nCount))
        end
    end

    print("========== 查询完成 ==========")
end

-- 查询星蕴升级所需材料
local function QueryXingYunUpgrade(nEquipPos, nGroup)
    if not tbStarStoneMaterialXingYunConfig then
        print("错误：配置未加载，请使用 update 命令更新配置")
        return
    end
    
    print(string.format("========== 星蕴升级材料查询 =========="))
    print(string.format("装备部位: %s (ID:%d), 组别: %d", tbEquipPosName[nEquipPos] or "未知", nEquipPos, nGroup))

    local bFound = false
    for _, tbInfo in ipairs(tbStarStoneMaterialXingYunConfig) do
        if tbInfo.EquipPos == nEquipPos and tbInfo.Group == nGroup then
            bFound = true
            print(string.format("  必需材料:"))
            
            -- 解析必需材料
            local szMaterial1 = tbInfo.Material1
            local nCount1, nItemId1 = ParseMaterial(szMaterial1)
            if nCount1 and nItemId1 then
                local szItemName = GetItemName(nItemId1)
                print(string.format("    %s x%d", szItemName, nCount1))
            end

            local szMaterial2 = tbInfo.Material2
            local nCount2, nItemId2 = ParseMaterial(szMaterial2)
            if nCount2 and nItemId2 then
                local szItemName = GetItemName(nItemId2)
                print(string.format("    %s x%d", szItemName, nCount2))
            end

            print(string.format("  可选材料 (需选择%d个):", tbInfo.OptCount))
            
            -- 解析可选材料
            local tbOptMaterials = {"MaterialOpt1", "MaterialOpt2", "MaterialOpt3"}
            for _, szOptKey in ipairs(tbOptMaterials) do
                local nOptItemId = tbInfo[szOptKey]
                if nOptItemId and nOptItemId ~= 0 then
                    local szItemName = GetItemName(nOptItemId)
                    print(string.format("    %s", szItemName))
                end
            end
        end
    end

    if not bFound then
        print("未找到该装备部位和组别的星蕴配置")
    end

    print("========== 查询完成 ==========")
end

-- 显示所有星魂道具列表
local function ShowAllStarStones()
    if not tbStarStoneMaterialConfig then
        print("错误：配置未加载，请使用 update 命令更新配置")
        return
    end

    print("========== 所有星魂道具列表 ==========")

    local tbList = {}
    for nTemplateId, tbInfo in pairs(tbStarStoneMaterialConfig) do
        table.insert(tbList, {nTemplateId, tbInfo.Name})
    end

    table.sort(tbList, function(a, b) return a[1] < b[1] end)

    for _, tbData in ipairs(tbList) do
        print(string.format("  ID:%d - %s", tbData[1], tbData[2]))
    end

    print(string.format("========== 共 %d 种星魂道具 ==========", #tbList))
end

-- 显示帮助信息
local function ShowHelp()
    print("========== 魂石、星蕴、星魂查询程序帮助 ==========")
    print("")
    print("【查询装备可镶嵌魂石】")
    print("  用法: hunshixingyunchaxun_embedded.exe equip <部位ID>")
    print("  装备部位ID:")
    for nPos, szName in pairs(tbEquipPosName) do
        print(string.format("    %d - %s", nPos, szName))
    end
    print("  示例: hunshixingyunchaxun_embedded.exe equip 0")
    print("")
    print("【查询星魂升级材料】")
    print("  用法: hunshixingyunchaxun_embedded.exe star <道具ID>")
    print("  示例: hunshixingyunchaxun_embedded.exe star 15811")
    print("  查看所有星魂道具ID: hunshixingyunchaxun_embedded.exe liststar")
    print("")
    print("【查询星蕴升级材料】")
    print("  用法: hunshixingyunchaxun_embedded.exe xingyun <部位ID> <组别>")
    print("  组别: 1 或 2")
    print("  示例: hunshixingyunchaxun_embedded.exe xingyun 0 1")
    print("")
    print("【更新配置】")
    print("  用法: hunshixingyunchaxun_embedded.exe update")
    print("  说明: 从源配置文件更新内置配置数据")
    print("")
    print("========== 帮助结束 ==========")
end

-- 主函数
local function main()
    -- 加载配置
    local bConfigLoaded = LoadEmbeddedConfig()

    local tbArgs = arg

    if #tbArgs == 0 then
        ShowHelp()
        return
    end

    local szCommand = tbArgs[1]

    if szCommand == "equip" then
        local nEquipPos = tonumber(tbArgs[2])
        if not nEquipPos then
            print("错误：请提供装备部位ID")
            print("用法: hunshixingyunchaxun_embedded.exe equip <部位ID>")
            return
        end
        QueryEquipCanInsetStones(nEquipPos)
    elseif szCommand == "star" then
        local nTemplateId = tonumber(tbArgs[2])
        if not nTemplateId then
            print("错误：请提供星魂道具ID")
            print("用法: hunshixingyunchaxun_embedded.exe star <道具ID>")
            return
        end
        QueryStarStoneUpgrade(nTemplateId)
    elseif szCommand == "xingyun" then
        local nEquipPos = tonumber(tbArgs[2])
        local nGroup = tonumber(tbArgs[3])
        if not nEquipPos or not nGroup then
            print("错误：请提供装备部位ID和组别")
            print("用法: hunshixingyunchaxun_embedded.exe xingyun <部位ID> <组别>")
            return
        end
        QueryXingYunUpgrade(nEquipPos, nGroup)
    elseif szCommand == "liststar" then
        ShowAllStarStones()
    elseif szCommand == "update" then
        if UpdateConfig() then
            LoadEmbeddedConfig()
            print("配置已重新加载")
        end
    elseif szCommand == "help" then
        ShowHelp()
    else
        print("错误：未知命令 " .. szCommand)
        print("使用 'hunshixingyunchaxun_embedded.exe help' 查看帮助")
    end
end

-- 执行主函数
main()
