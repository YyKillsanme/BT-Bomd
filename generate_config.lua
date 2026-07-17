-- 配置数据生成脚本
-- 将tab文件转换为Lua数据表

local CONFIG_PATH = "g:\\FT-product\\Setting\\Item\\Other\\"
-- 输出目录，留空表示当前工作目录（跨平台，避免 Windows 反斜杠导致其他系统无法定位）
local OUTPUT_PATH = ""

-- 按制表符切分一行，保留空字段（含末尾空字段）
local function SplitByTab(szLine)
    -- 去除行尾的回车符（兼容 Windows 的 \r\n 换行）
    szLine = string.gsub(szLine, "\r$", "")
    local tbFields = {}
    local nStart = 1
    while true do
        local nPos = string.find(szLine, "\t", nStart, true)
        if not nPos then
            table.insert(tbFields, string.sub(szLine, nStart))
            break
        end
        table.insert(tbFields, string.sub(szLine, nStart, nPos - 1))
        nStart = nPos + 1
    end
    return tbFields
end

-- 读取tab文件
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

    -- 解析表头（保留空字段以保证列对齐）
    local tbHeaders = SplitByTab(szHeader)

    -- 读取数据行
    local tbResult = {}
    for szLine in file:lines() do
        if szLine and szLine ~= "" then
            local tbValues = SplitByTab(szLine)

            local tbRow = {}
            for i, szCol in ipairs(tbHeaders) do
                local szValue = tbValues[i] or ""
                -- 尝试转换为数字
                local nValue = tonumber(szValue)
                tbRow[szCol] = nValue or szValue
            end
            table.insert(tbResult, tbRow)
        end
    end

    file:close()
    return tbResult
end

-- 生成Stone配置
local function GenerateStoneConfig()
    print("正在生成Stone配置...")
    local tbData = ReadTabFile(CONFIG_PATH .. "Stone.tab")
    if not tbData then
        return false
    end

    local file = io.open(OUTPUT_PATH .. "config_stone.lua", "w")
    if not file then
        print("错误：无法创建配置文件")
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
    return true
end

-- 生成StarStoneMaterial配置
local function GenerateStarStoneMaterialConfig()
    print("正在生成StarStoneMaterial配置...")
    local tbData = ReadTabFile(CONFIG_PATH .. "StarStoneMaterial.tab")
    if not tbData then
        return false
    end

    local file = io.open(OUTPUT_PATH .. "config_starstone.lua", "w")
    if not file then
        print("错误：无法创建配置文件")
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
    return true
end

-- 生成StarStoneMaterial_XingYun配置
local function GenerateStarStoneMaterialXingYunConfig()
    print("正在生成StarStoneMaterial_XingYun配置...")
    local tbData = ReadTabFile(CONFIG_PATH .. "StarStoneMaterial_XingYun.tab")
    if not tbData then
        return false
    end

    local file = io.open(OUTPUT_PATH .. "config_xingyun.lua", "w")
    if not file then
        print("错误：无法创建配置文件")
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
    return true
end

-- 主函数
local function main()
    print("========== 开始生成配置文件 ==========")
    print("配置路径: " .. CONFIG_PATH)
    print("输出路径: " .. OUTPUT_PATH)
    print("")

    local bResult1 = GenerateStoneConfig()
    local bResult2 = GenerateStarStoneMaterialConfig()
    local bResult3 = GenerateStarStoneMaterialXingYunConfig()

    print("")
    if bResult1 and bResult2 and bResult3 then
        print("========== 配置文件生成完成 ==========")
    else
        print("========== 配置文件生成失败 ==========")
    end
end

main()
