-- filters/novella-audio.lua
--
-- Novella-specific AST transformations for the audio source pipeline.
-- Runs on CodeBlock and Header elements before Markdown is generated.
-- Keeps _prepare_audio_source generic.

local current_chapter = ""

-- Helper: apply per-line substitutions to code block text
local function map_lines(text, fn)
  local out = {}
  for line in text:gmatch("([^\n]*)\n?") do
    table.insert(out, fn(line))
  end
  return table.concat(out, "\n")
end

-- Helper: join wrapped prose lines (non-empty lines joined with spaces,
-- empty lines become paragraph breaks). Used for The Terminal chapter
-- where txt code blocks contain prose that should be read as flowing text.
local function join_prose_lines(text)
  local paragraphs = {}
  local buf = {}
  for line in text:gmatch("([^\n]*)\n?") do
    if line == "" then
      if #buf > 0 then
        table.insert(paragraphs, table.concat(buf, " "))
        buf = {}
      end
    else
      table.insert(buf, line:match("^%s*(.-)%s*$"))
    end
  end
  if #buf > 0 then
    table.insert(paragraphs, table.concat(buf, " "))
  end
  return table.concat(paragraphs, "\n\n")
end

-- Roman numeral conversion in headers
function Header(el)
  local text = pandoc.utils.stringify(el):gsub("%s*%{#[^}]*%}$", "")
  local orig = text
  text = text:gsub("Part I([^I])", "Part 1%1")
  text = text:gsub("Part II([^I])", "Part 2%1")
  text = text:gsub("Part III", "Part 3")
  if el.level == 3 and text:match("^Chapter ") then
    current_chapter = text
  end
  if text ~= orig then
    el.content = pandoc.Inlines({pandoc.Str(text)})
    el.attr = pandoc.Attr("", {})
  end
  return el
end

-- Per-language code block content transformations
function CodeBlock(el)
  local lang = el.classes[1] or ""

  if lang == "ini" then
    el.text = map_lines(el.text, function(line)
      return line:gsub("%-", " dash ")
    end)
    return el
  end

  if lang == "txt" then
    local is_terminal = current_chapter:match("The Terminal") ~= nil
    el.text = map_lines(el.text, function(line)
      line = line:gsub("%?%?%?", "unknown")
      line = line:gsub("~", "home")
      line = line:gsub("J\u{00FC}rgen", "your-gen")
      line = line:gsub("\u{2E2E}\u{2E2E}", " question mark, question mark ")
      if line:match("^%$ cat") then
        line = "bash Command: Cat. " .. line:sub(6)
      elseif line:match("^%$") then
        line = "bash command:" .. line:sub(2)
      end
      if line:match("^# ") then
        line = line:sub(3)
      end
      if is_terminal and line:match("^>") then
        line = "open prompt:" .. line:sub(2)
      end
      return line
    end)
    if is_terminal then
      el.text = join_prose_lines(el.text)
    end
    return el
  end

  if lang == "bash" then
    el.text = map_lines(el.text, function(line)
      line = line:gsub("\u{2E2E}\u{2E2E}", " question mark, question mark ")
      if line:match("^%$ cat") then
        line = "bash Command: Cat. " .. line:sub(6)
      elseif line:match("^%$") then
        line = "bash command:" .. line:sub(2)
      end
      return line
    end)
    return el
  end
end
