vim.cmd("set expandtab")
vim.cmd("set tabstop=4")
vim.cmd("set softtabstop=4")
vim.cmd("set shiftwidth=4")
vim.g.mapleader = " "

-- Ctrl+Left / Ctrl+Right move by word (terminals don't do this by default).
vim.keymap.set({ "n", "x", "o" }, "<C-Left>", "b", { desc = "Previous word" })
vim.keymap.set({ "n", "x", "o" }, "<C-Right>", "w", { desc = "Next word" })
vim.keymap.set("i", "<C-Left>", "<C-o>b", { desc = "Previous word" })
vim.keymap.set("i", "<C-Right>", "<C-o>w", { desc = "Next word" })
vim.keymap.set("c", "<C-Left>", "<S-Left>", { desc = "Previous word" })
vim.keymap.set("c", "<C-Right>", "<S-Right>", { desc = "Next word" })
