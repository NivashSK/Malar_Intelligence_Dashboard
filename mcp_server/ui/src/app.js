import { App, applyDocumentTheme, applyHostStyleVariables } from "@modelcontextprotocol/ext-apps";

const root = document.getElementById("root");
const app = new App({ name: "Malar Silks SQL Explorer", version: "1.0.0" }, {});
let state = { connection: null, tables: [], filter: "", selected: null };

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function render() {
  const c = state.connection;
  const rows = (state.tables || []).filter((t) =>
    !state.filter || t.table_name.toLowerCase().includes(state.filter.toLowerCase())
  );
  const kpis = c
    ? `<div class="grid">
         <div class="kpi"><div class="kpi-lbl">Database</div><div class="kpi-val">${esc(c.server?.database_name)}</div></div>
         <div class="kpi"><div class="kpi-lbl">Tables</div><div class="kpi-val">${esc(c.object_counts?.tables)}</div></div>
         <div class="kpi"><div class="kpi-lbl">Size</div><div class="kpi-val">${Number(c.files_mb?.ROWS || 0).toFixed(0)} MB</div></div>
         <div class="kpi"><div class="kpi-lbl">Compat</div><div class="kpi-val">${esc(c.server?.compat_level)}</div></div>
       </div>`
    : "";

  const tblRows = rows.slice(0, 60).map((t) =>
    `<tr class="row" data-tbl="${esc(t.table_name)}">
       <td><strong>${esc(t.table_name)}</strong></td>
       <td class="num">${Number(t.approx_rows || 0).toLocaleString("en-IN")}</td>
       <td class="num">${Number(t.reserved_mb || 0).toFixed(2)}</td>
     </tr>`
  ).join("");

  const detailHtml = state.selected
    ? `<div class="detail">
         <strong>${esc(state.selected.table_name)}</strong>
         — ${state.selected.column_count} cols · ${Number(state.selected.stats?.approx_rows || 0).toLocaleString("en-IN")} rows
         <div style="margin-top:6px;max-height:180px;overflow:auto;font-size:11px;color:var(--muted)">
           ${(state.selected.columns || []).slice(0, 40).map((col) =>
             `<div>${esc(col.column_name)} <code>${esc(col.data_type)}</code></div>`
           ).join("")}
         </div>
       </div>`
    : "";

  root.innerHTML = `
    <div class="hdr">
      <div class="title">Malar Silks · SQL Schema Explorer</div>
      <span class="badge">READ-ONLY</span>
    </div>
    ${kpis}
    <input id="q" placeholder="Filter tables..." value="${esc(state.filter)}" />
    <table>
      <thead><tr><th>Table Name</th><th class="num">Approx Rows</th><th class="num">Reserved MB</th></tr></thead>
      <tbody>${tblRows || '<tr><td colspan="3">No tables matched.</td></tr>'}</tbody>
    </table>
    ${detailHtml}
  `;

  const input = document.getElementById("q");
  if (input) {
    input.addEventListener("input", (e) => {
      state.filter = e.target.value;
      render();
      const next = document.getElementById("q");
      if (next) { next.focus(); next.setSelectionRange(state.filter.length, state.filter.length); }
    });
  }
  root.querySelectorAll("tr.row").forEach((tr) => {
    tr.addEventListener("click", async () => {
      const tbl = tr.getAttribute("data-tbl");
      if (!tbl) return;
      try {
        const res = await app.callServerTool({ name: "describe_table", arguments: { table_name: tbl } });
        state.selected = res?.structuredContent || null;
        render();
      } catch (err) {
        console.error("describe_table failed", err);
      }
    });
  });
}

app.ontoolresult = (result) => {
  if (result?.structuredContent) {
    state.connection = result.structuredContent.connection || null;
    state.tables = result.structuredContent.tables || [];
    render();
  }
};

app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

await app.connect();
const ctx = app.getHostContext();
if (ctx?.theme) applyDocumentTheme(ctx.theme);
if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
render();
