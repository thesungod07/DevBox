local M = {}
local state = require("settings_state")

local uv = vim.uv or vim.loop

-- pywal.nvim reads colors-wal.vim, but the rest of the desktop reads
-- colors-waybar.css. Keep the Vim palette in sync with the CSS palette so
-- Neovim always matches the current wallpaper/theme.
local wal_colors_vim = vim.fn.expand("~/.cache/wal/colors-wal.vim")
local wal_colors_css = vim.fn.expand("~/.cache/wal/colors-waybar.css")
local wal_dir = vim.fn.expand("~/.cache/wal")

local PALETTE_KEYS = {
    "background", "foreground", "cursor",
    "color0", "color1", "color2", "color3", "color4", "color5", "color6", "color7",
    "color8", "color9", "color10", "color11", "color12", "color13", "color14", "color15",
}

local last_palette_stamp = nil

local function read_file(path)
    local fd = uv.fs_open(path, "r", 420)
    if not fd then
        return nil
    end
    local stat = uv.fs_fstat(fd)
    if not stat or stat.size <= 0 then
        uv.fs_close(fd)
        return ""
    end
    local data = uv.fs_read(fd, stat.size, 0)
    uv.fs_close(fd)
    return data
end

local function write_file(path, data)
    local fd = uv.fs_open(path, "w", 420)
    if not fd then
        return false
    end
    uv.fs_write(fd, data, 0)
    uv.fs_close(fd)
    return true
end

local function parse_waybar_css(text)
    local colors = {}
    for name, value in text:gmatch("@define%-color%s+([%w_]+)%s+(#[%x]+)%s*;") do
        colors[name] = value
    end
    for _, key in ipairs(PALETTE_KEYS) do
        if not colors[key] then
            return nil
        end
    end
    return colors
end

local function palette_vim_text(colors)
    local wallpaper = ""
    local current = read_file(wal_colors_vim)
    if current then
        wallpaper = current:match('let wallpaper%s*=%s*"([^"]*)"') or wallpaper
    end

    local lines = {
        '" Generated from ~/.cache/wal/colors-waybar.css',
        'let wallpaper  = "' .. wallpaper .. '"',
        'let background = "' .. colors.background .. '"',
        'let foreground = "' .. colors.foreground .. '"',
        'let cursor     = "' .. colors.cursor .. '"',
        "",
        '" Colors',
    }
    for i = 0, 15 do
        local key = "color" .. i
        local spacing = i < 10 and "  = " or " = "
        lines[#lines + 1] = "let " .. key .. spacing .. '"' .. colors[key] .. '"'
    end
    return table.concat(lines, "\n") .. "\n"
end

local function css_is_newer()
    local css = uv.fs_stat(wal_colors_css)
    if not css then
        return false
    end
    local vim_file = uv.fs_stat(wal_colors_vim)
    if not vim_file then
        return true
    end
    if css.mtime.sec ~= vim_file.mtime.sec then
        return css.mtime.sec > vim_file.mtime.sec
    end
    return (css.mtime.nsec or 0) > (vim_file.mtime.nsec or 0)
end

local function sync_palette_file()
    if not css_is_newer() then
        return false
    end
    local css = read_file(wal_colors_css)
    if not css then
        return false
    end
    local colors = parse_waybar_css(css)
    if not colors then
        return false
    end
    return write_file(wal_colors_vim, palette_vim_text(colors))
end

local function palette_stamp()
    local stat = uv.fs_stat(wal_colors_vim)
    if not stat then
        return nil
    end
    return tostring(stat.mtime.sec) .. ":" .. tostring(stat.mtime.nsec)
end

local function refresh_bars()
    vim.cmd("redrawstatus")
    local ok_lualine, lualine = pcall(require, "lualine")
    if ok_lualine and lualine.refresh then
        lualine.refresh({
            place = { "statusline", "tabline", "winbar" },
            trigger = "colorscheme",
        })
    end
end

local function sync_lualine_theme(theme_name)
    local ok_lualine, lualine = pcall(require, "lualine")
    if not ok_lualine or not lualine.get_config or not lualine.setup then
        return
    end

    local cfg = lualine.get_config()
    if not cfg or type(cfg) ~= "table" then
        return
    end

    cfg.options = cfg.options or {}
    cfg.options.theme = theme_name
    lualine.setup(cfg)
end

local function apply_pywal_plugin_overrides()
    local bg = vim.g.background or "#0a0a0a"
    local fg = vim.g.foreground or "#eeeeec"
    local c1 = vim.g.color1 or "#cc0000"
    local c2 = vim.g.color2 or "#4e9a06"
    local c3 = vim.g.color3 or "#832323"
    local c4 = vim.g.color4 or "#812f2f"
    local c5 = vim.g.color5 or "#9a1e1f"
    local c6 = vim.g.color6 or "#803939"
    local c8 = vim.g.color8 or "#6a5656"
    local c9 = vim.g.color9 or "#A71315"

    -- These are configured during startup in cmdline/noice config and need to
    -- be reapplied when returning to pywal.
    vim.api.nvim_set_hl(0, "NoiceCmdlineIcon", { fg = c9 })
    vim.api.nvim_set_hl(0, "NoiceCmdlinePopupBorder", { fg = c5 })
    vim.api.nvim_set_hl(0, "NotifyINFOBorder", { fg = c5 })
    vim.api.nvim_set_hl(0, "NotifyINFOIcon", { fg = c9 })
    vim.api.nvim_set_hl(0, "NotifyINFOTitle", { fg = c5 })

    -- Neo-tree groups are not covered by pywal.nvim (it supports nvim-tree).
    vim.api.nvim_set_hl(0, "NeoTreeNormal", { fg = fg, bg = bg })
    vim.api.nvim_set_hl(0, "NeoTreeNormalNC", { fg = fg, bg = bg })
    vim.api.nvim_set_hl(0, "NeoTreeWinSeparator", { fg = c1, bg = bg })

    -- Syntax colours are derived from the active wallpaper palette. They used
    -- to be hardcoded (a fixed Tango set), which is why Neovim kept the old
    -- colours after the theme/wallpaper changed.
    local syntax = {
        Comment = { fg = c8, italic = true },
        String = { fg = c2 },
        Character = { fg = c2 },
        Function = { fg = c4, bold = true },
        Identifier = { fg = c6 },
        Statement = { fg = c5, bold = true },
        Keyword = { fg = c5 },
        Conditional = { fg = c5 },
        Repeat = { fg = c5 },
        Type = { fg = c6 },
        StorageClass = { fg = c6 },
        Structure = { fg = c6 },
        Constant = { fg = c3 },
        Number = { fg = c3 },
        Boolean = { fg = c3 },
        Operator = { fg = fg },
        PreProc = { fg = c5 },
        Special = { fg = c6 },
        Todo = { fg = bg, bg = c3, bold = true },
        Error = { fg = c1, bold = true, underline = true },
    }
    for group, opts in pairs(syntax) do
        vim.api.nvim_set_hl(0, group, opts)
    end

    local treesitter = {
        ["@comment"] = { fg = c8, italic = true },
        ["@string"] = { fg = c2 },
        ["@function"] = { fg = c4, bold = true },
        ["@function.call"] = { fg = c4 },
        ["@keyword"] = { fg = c5 },
        ["@type"] = { fg = c6 },
        ["@variable"] = { fg = fg },
        ["@constant"] = { fg = c3 },
        ["@number"] = { fg = c3 },
    }
    for group, opts in pairs(treesitter) do
        vim.api.nvim_set_hl(0, group, opts)
    end
end

local function set_colorscheme(theme)
    local ok, err = pcall(vim.cmd, "colorscheme " .. theme)
    if not ok then
        vim.notify("Theme not available: " .. theme .. " (" .. tostring(err) .. ")", vim.log.levels.ERROR)
        return false
    end
    return true
end

function M.apply_theme(theme)
    if not set_colorscheme(theme) then
        return
    end

    vim.g.current_theme = theme
    state.set("theme", theme)
    sync_lualine_theme("auto")
    refresh_bars()
end

function M.use_pywal()
    sync_palette_file()
    vim.cmd("source " .. vim.fn.fnameescape(wal_colors_vim))

    -- Prefer official colorscheme path so plugins listening to ColorScheme update.
    if not set_colorscheme("pywal") then
        -- Fallback for pywal.nvim variants that only expose setup().
        local ok, pywal = pcall(require, "pywal")
        if ok and pywal.setup then
            pywal.setup()
            vim.g.colors_name = "pywal"
            vim.api.nvim_exec_autocmds("ColorScheme", { pattern = "pywal" })
        else
            return
        end
    end

    -- pywal.nvim's colors/pywal.vim does not set colors_name itself.
    vim.g.colors_name = "pywal"
    vim.g.current_theme = "pywal"
    state.set("theme", "pywal")
    last_palette_stamp = palette_stamp()

    -- Schedule once to run after colorscheme listeners from other plugins.
    vim.schedule(function()
        apply_pywal_plugin_overrides()
        sync_lualine_theme("pywal-nvim")
        refresh_bars()
    end)
end

local function reapply_pywal_if_changed()
    if vim.g.current_theme ~= "pywal" then
        return
    end

    sync_palette_file()
    local stamp = palette_stamp()
    if not stamp or stamp == last_palette_stamp then
        return
    end

    M.use_pywal()
end

function M.init()
    vim.g.current_theme = state.get("theme", "tokyonight")

    vim.api.nvim_create_user_command("ThemeReload", function()
        if vim.g.current_theme == "pywal" then
            M.use_pywal()
        else
            M.apply_theme(vim.g.current_theme)
        end
        vim.notify("Theme reloaded", vim.log.levels.INFO)
    end, { desc = "Reload the active theme (after a wallpaper/theme change)" })

    vim.api.nvim_create_user_command("ThemePywal", function()
        M.use_pywal()
    end, { desc = "Use pywal for all highlights" })

    vim.api.nvim_create_user_command("ThemeFileTokyo", function()
        M.apply_theme("tokyonight")
    end, { desc = "Switch full theme to tokyonight" })

    vim.api.nvim_create_user_command("ThemeFileGruvbox", function()
        M.apply_theme("gruvbox")
    end, { desc = "Switch full theme to gruvbox" })

    vim.api.nvim_create_user_command("ThemeFileKanagawa", function()
        M.apply_theme("kanagawa")
    end, { desc = "Switch full theme to kanagawa" })

    vim.api.nvim_create_user_command("ThemeFileCatppuccin", function()
        M.apply_theme("catppuccin-macchiato")
    end, { desc = "Switch full theme to catppuccin macchiato" })

    vim.api.nvim_create_user_command("ThemeFileRosePine", function()
        M.apply_theme("rose-pine")
    end, { desc = "Switch full theme to rose-pine" })

    vim.api.nvim_create_user_command("ThemeFileNord", function()
        M.apply_theme("nord")
    end, { desc = "Switch full theme to nord" })

    vim.api.nvim_create_user_command("ThemeFileEverforest", function()
        M.apply_theme("everforest")
    end, { desc = "Switch full theme to everforest" })

    vim.api.nvim_create_user_command("ThemeFileOneDark", function()
        M.apply_theme("onedark")
    end, { desc = "Switch full theme to onedark" })

    vim.api.nvim_create_user_command("ThemeFileCarbonfox", function()
        M.apply_theme("carbonfox")
    end, { desc = "Switch full theme to carbonfox" })

    vim.api.nvim_create_user_command("ThemeFileGithub", function()
        M.apply_theme("github_dark_dimmed")
    end, { desc = "Switch full theme to github dark dimmed" })

    vim.api.nvim_create_user_command("ThemeFileVSCode", function()
        M.apply_theme("vscode")
    end, { desc = "Switch full theme to vscode" })

    vim.api.nvim_create_user_command("ThemeFileGruvboxMaterial", function()
        M.apply_theme("gruvbox-material")
    end, { desc = "Switch full theme to gruvbox material" })

    vim.api.nvim_create_autocmd("ColorScheme", {
        group = vim.api.nvim_create_augroup("ui-theme-refresh-bars", { clear = true }),
        callback = function()
            refresh_bars()
        end,
    })

    -- Pick up palette changes when the user comes back to Neovim.
    vim.api.nvim_create_autocmd({ "FocusGained", "BufEnter" }, {
        group = vim.api.nvim_create_augroup("ui-theme-palette-watch", { clear = true }),
        callback = vim.schedule_wrap(reapply_pywal_if_changed),
    })

    -- Watch ~/.cache/wal so a wallpaper/theme change is applied live.
    local watcher = uv.new_fs_event()
    local timer = uv.new_timer()
    if watcher and timer then
        local ok = pcall(function()
            return watcher:start(wal_dir, {}, function(err)
                if err then
                    return
                end
                timer:stop()
                timer:start(300, 0, vim.schedule_wrap(reapply_pywal_if_changed))
            end)
        end)
        if not ok then
            watcher:close()
            timer:close()
        end
    end

    vim.schedule(function()
        local startup_theme = state.get("theme", "tokyonight")
        if startup_theme == "pywal" then
            M.use_pywal()
        else
            M.apply_theme(startup_theme)
        end
    end)
end

return M
