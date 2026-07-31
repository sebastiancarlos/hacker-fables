-- filters/novella-man.lua
--
-- Novella-specific man page tweaks.
-- Adds vertical whitespace around the "WHITESPACE" section heading
-- to visually represent the Whitespace programming language page.

local br = ("<br>\n"):rep(9) .. "<br>"

return {
  Header = function(el)
    if FORMAT ~= "man" then return nil end
    if el.level ~= 1 then return nil end
    if pandoc.utils.stringify(el.content):find("WHITESPACE") then
      return {
        pandoc.RawBlock("man", "\n.nf\n" .. br .. "\n.fi\n"),
        el,
        pandoc.RawBlock("man", "\\ \n.br\n.nf\n" .. br .. "\n.fi\n"),
      }
    end
  end,
}
