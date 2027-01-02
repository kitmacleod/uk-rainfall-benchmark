-- Puts each table in a box that scrolls sideways, so that wide tables do not widen the page on a
-- phone. The tab stop lets people scroll it with the keyboard.
function Table(el)
  local attributes = { tabindex = "0", role = "group", ["aria-label"] = "Table" }
  return pandoc.Div({ el }, pandoc.Attr("", { "scroll" }, attributes)), false
end
