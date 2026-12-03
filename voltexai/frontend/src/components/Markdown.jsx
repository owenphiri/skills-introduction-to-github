// src/components/Markdown.jsx — tiny, safe Markdown renderer for AI replies
// (headings, bold, inline code, bullet/numbered lists, tables). No raw HTML.
import { Fragment } from "react";

function inline(text, key) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) return <strong key={`${key}-${i}`}>{p.slice(2, -2)}</strong>;
    if (p.startsWith("`") && p.endsWith("`")) return <code key={`${key}-${i}`}>{p.slice(1, -1)}</code>;
    return <Fragment key={`${key}-${i}`}>{p}</Fragment>;
  });
}

const cells = (row) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

export function Markdown({ text = "" }) {
  const lines = text.split("\n");
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (/^\s*\|.*\|\s*$/.test(line)) {
      const rows = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) rows.push(lines[i++]);
      const body = rows.filter((r) => !/^\s*\|[\s:-]+\|[\s|:-]*$/.test(r));
      const [head, ...rest] = body;
      out.push(
        <table key={`t${i}`} className="vx-md-table">
          {head && <thead><tr>{cells(head).map((c, j) => <th key={j}>{inline(c, `h${j}`)}</th>)}</tr></thead>}
          <tbody>{rest.map((r, ri) => (
            <tr key={ri}>{cells(r).map((c, j) => <td key={j}>{inline(c, `c${ri}${j}`)}</td>)}</tr>
          ))}</tbody>
        </table>,
      );
      continue;
    }
    if (/^\s*([-*]|\d+\.)\s+/.test(line)) {
      const ordered = /^\s*\d+\./.test(line);
      const items = [];
      while (i < lines.length && /^\s*([-*]|\d+\.)\s+/.test(lines[i])) {
        items.push(lines[i++].replace(/^\s*([-*]|\d+\.)\s+/, ""));
      }
      const List = ordered ? "ol" : "ul";
      out.push(<List key={`l${i}`}>{items.map((it, j) => <li key={j}>{inline(it, `li${i}${j}`)}</li>)}</List>);
      continue;
    }
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) {
      out.push(<p key={`h${i}`} className="vx-md-h">{inline(h[2], `hh${i}`)}</p>);
    } else if (line.trim()) {
      out.push(<p key={`p${i}`}>{inline(line, `p${i}`)}</p>);
    }
    i += 1;
  }
  return <div className="vx-md">{out}</div>;
}
