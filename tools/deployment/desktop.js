(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const node = (tag, value, cls) => {
    const n = document.createElement(tag);
    if (value !== undefined) n.textContent = value;
    if (cls) n.className = cls;
    return n;
  };
  const button = (label, click) => {
    const n = node("button", label);
    n.onclick = click;
    return n;
  };
  const option = (select, text, value) => select.add(new Option(text, value));
  const check = (parent, text, checked = false) => {
    const label = node("label");
    const box = node("input");
    box.type = "checkbox";
    box.checked = checked;
    label.append(box, document.createTextNode(" " + text));
    parent.append(label);
    return box;
  };
  let state, stamp, busy = false, view = "Deployment", after = null;
  const selected = new Set();
  const dialog = $("dialog");
  const modal = title => {
    $("dialog-title").textContent = title;
    const body = $("dialog-body");
    body.replaceChildren();
    if (!dialog.open) dialog.showModal();
    return body;
  };
  $("close-dialog").onclick = () => dialog.close();
  function feedback(text, error = false) {
    $("feedback").textContent = text;
    $("feedback").classList.toggle("error", error);
  }
  function call(action, args = {}, next = null) {
    if (busy) return;
    busy = true;
    after = next;
    if (dialog.open) dialog.close();
    renderControls();
    feedback(action === "refresh" ? "Reading main and installed files…" : "Checking inventory and applying your selection…");
    window.chrome.webview.postMessage({session: "__SESSION__", action, args, stamp});
  }
  window.chrome.webview.addEventListener("message", event => {
    busy = false;
    if (event.data.error) {
      feedback(event.data.error, true);
      after = null;
      renderControls();
      return;
    }
    state = event.data.state;
    stamp = event.data.stamp;
    feedback([state.stale, state.message].filter(Boolean).join(" · ") || "Inventory refreshed.");
    document.dispatchEvent(new CustomEvent("workbench-records", {detail: state}));
    render();
    if (after) after();
    after = null;
  });
  const nav = $("desk-nav");
  for (const name of ["Deployment", "Dashboard"]) nav.append(button(name, () => { view = name; renderControls(); }));
  function renderControls() {
    $("deploy").hidden = view !== "Deployment";
    document.querySelector("main > .workspace").hidden = view !== "Dashboard";
    for (const n of nav.children) n.setAttribute("aria-current", String(n.textContent === view));
    for (const b of $("deploy").querySelectorAll("button")) b.disabled = busy || !state;
    $("refresh").disabled = busy;
    if (!state) return;
    const can = side => state.items.some(i => i[side].pending && (!selected.size || selected.has(i.uid)));
    $("update").disabled = busy || !!state.stale || !can("client");
    $("package").disabled = busy || !!state.stale || !state.confirmed;
    $("mark").disabled = busy || !state.confirmed || !state.packages.length;
    $("undo").disabled = busy || !state.history.some(e => e.status === "deployed");
    $("update").textContent = selected.size ? "Update selected client artifacts" : "Update all eligible client artifacts";
  }
  function versionText(r) {
    return r === null ? "Absent" : r.version + (r.artifact ? " · " + r.artifact.filename : "");
  }
  function render() {
    $("instance").textContent = state.profile + " · main " + state.head.slice(0, 8);
    $("client-count").textContent = state.items.filter(i => i.client.pending).length;
    $("server-count").textContent = state.items.filter(i => i.server.pending).length;
    $("server-label").textContent = state.confirmed ? "Server updates" : "Provisional server updates";
    $("baseline-note").textContent = state.confirmed ? "Server baseline confirmed." :
      "Server baseline is provisional. Import a fresh inventory or confirm the recorded baseline to prepare a package.";
    const list = $("deploy-list");
    list.replaceChildren();
    for (const i of state.items.filter(i => {
      const search = (i.name + " " + i.slug + " " + i.acronym).toLowerCase().includes($("find-project").value.toLowerCase());
      const filter = $("show").value;
      return search && (filter === "all" || filter === "pending" && (i.client.pending || i.server.pending) ||
        filter === "enrolled" && (i.client.enrolled || i.server.enrolled) ||
        filter === "issues" && (i.files.length && i.client.problem || i.client.enrolled && i.client.problem || i.server.enrolled && i.server.problem || i.warnings.length));
    })) {
      const row = node("article", undefined, "deploy-row");
      const line = node("div", undefined, "project-line");
      const left = node("div", undefined, "selection");
      const box = check(left, i.acronym && !i.name.includes("(" + i.acronym + ")") ? i.name + " (" + i.acronym + ")" : i.name, selected.has(i.uid));
      box.onchange = () => { box.checked ? selected.add(i.uid) : selected.delete(i.uid); renderControls(); };
      line.append(left, button("Manage", () => manage(i)));
      row.append(line, node("p", i.summary));
      const versions = node("div", undefined, "versions");
      for (const [name, value] of [["Client", i.client.installed], ["Recorded server", i.server.installed], ["Available", i.current]]) {
        const cell = node("span", name + " ");
        cell.append(node("b", value));
        versions.append(cell);
      }
      row.append(versions);
      const flags = [i.disabled ? "Disabled in client" : "", i.client.enrolled || i.files.length ? i.client.problem : "Client · " + i.client.policy,
        i.server.enrolled ? i.server.problem : i.server_ok ? "Server excluded" : i.server.problem,
        i.client.pinned ? "Client pinned · " + i.client.desired : "", i.server.pinned ? "Server pinned · " + i.server.desired : "",
        i.server_ok && i.client.pending ? "Coordinate with the server before multiplayer." : "",
        /FAIL/.test(i.runtime) ? i.runtime + " · " + i.evidence : "", ...(i.warnings || [])].filter(Boolean);
      if (flags.length) row.append(node("small", flags.join(" · "), "attention"));
      list.append(row);
    }
    if (!list.children.length) list.append(node("article", "No matching projects.", "deploy-row"));
    renderControls();
  }
  function manage(i) {
    const body = modal(i.name);
    body.append(node("p", i.summary), node("p", i.runtime + " · " + i.evidence, "muted"),
      node("p", i.files.join(" · ") || "No client installation."));
    for (const side of ["client", "server"]) {
      const section = node("section");
      section.append(node("h3", side === "client" ? "Client" : "Server"));
      const enroll = check(section, "Enrolled", i[side].enrolled);
      const select = node("select");
      select.setAttribute("aria-label", side + " release");
      option(select, "Track finalized current release", "");
      for (const h of i.history) option(select, h.label + " · " + h.filename, h.sha);
      select.value = i[side].pinned || "";
      const apply = button("Save " + side + " policy", () => call("rule", {uid:i.uid, side, enrolled:enroll.checked, pin:select.value || null}));
      apply.disabled = side === "server" && !i.server_ok;
      section.append(select, apply);
      body.append(section);
    }
  }
  function reconcile() {
    const body = modal("Reconcile server inventory");
    body.append(node("p", "Choose a ZIP or a copied mods folder. Review the observed filenames and identities before updating the record on main."),
      button("Import ZIP", () => call("zip", {}, reconcile)), button("Import folder", () => call("folder", {}, reconcile)));
    const review = state.review;
    if (review) {
      body.append(node("p", "Scanned " + new Date(review.at).toLocaleString()));
      const picks = new Map();
      for (const r of review.report) {
        const section = node("section");
        const title = (state.items.find(i => i.uid === r.uid)?.name || r.uid) + " · " + r.status;
        if (!["Matches record", "Unresolved / disabled"].includes(r.status)) picks.set(r.uid, check(section, title));
        else section.append(node("b", title));
        section.append(node("p", "Recorded · " + versionText(r.old)), node("p", "Observed · " + (r.files.join(", ") || "Absent")));
        for (const file of state.server_inventory.filter(f => r.files.includes(f.name))) {
          const details = node("details");
          details.append(node("summary", [file.mod.id, file.mod.version, file.enabled ? "Enabled" : "Disabled"].filter(Boolean).join(" · ")),
            node("pre", file.name + "\nSHA-256 " + file.sha));
          section.append(details);
        }
        body.append(section);
      }
      const details = node("details");
      details.append(node("summary", "Third-party and unresolved server files"));
      for (const r of state.server_inventory.filter(r => r.kind !== "Workbench"))
        details.append(node("p", r.kind + " · " + r.name));
      body.append(details, button("Approve reviewed matches and selected corrections", () =>
        call("approve", {ids:[...picks].filter(([,b]) => b.checked).map(([k]) => k)}, reconcile)));
    }
    body.append(node("hr"), button("I confirm the recorded baseline", () => call("baseline")));
  }
  function packages() {
    const body = modal("Prepare server package");
    const full = check(body, "Full enrolled Workbench package (includes unchanged artifacts)");
    if (!state.server_inventory.length) body.append(node("p", "The baseline was confirmed manually. Third-party server dependencies have no observed inventory.", "attention"));
    body.append(button("Add manually supplied third-party replacement", () => call("third", {}, packages)));
    const third = check(body, "Include selected third-party replacements · " + (state.third.join(", ") || "None"));
    third.checked = !!state.third.length;
    const ids = [...selected].filter(u => state.items.find(i => i.uid === u).server.enrolled);
    const generate = button("Generate package", () => call("package", {
      ids,
      full:full.checked, third:third.checked
    }));
    generate.disabled = selected.size > 0 && !ids.length;
    body.append(generate);
  }
  function mark() {
    const body = modal("Mark as deployed");
    for (const p of [...state.packages].reverse()) {
      const section = node("section");
      section.append(node("h3", new Date(p.at).toLocaleString() + " · " + p.id.slice(0,8)));
      const picks = [];
      for (const c of p.changes) {
        const box = check(section, versionText(c.old) + " → " + versionText(c.new), !p.confirmed.includes(c.key));
        box.disabled = p.confirmed.includes(c.key);
        picks.push([c.key,box]);
      }
      section.append(button("Confirm checked changes", () => call("confirm", {key:p.id,ids:picks.filter(([,b]) => b.checked && !b.disabled).map(([k]) => k)})));
      body.append(section);
    }
  }
  function history() {
    const body = modal("Deployment history");
    if (!state.history.length) body.append(node("p", "No deployments recorded."));
    for (const e of state.history) {
      const section = node("details");
      section.append(node("summary", new Date(e.at || e.started).toLocaleString() + " · " + (e.action || "Client · " + e.status)),
        node("pre", JSON.stringify(e, null, 2)));
      if (e.action === "Deployment confirmed") section.append(button("Prepare rollback package", () => call("rollback", {key:e.id})));
      body.append(section);
    }
  }
  function inventory() {
    const body = modal("Installed client inventory");
    for (const kind of ["Workbench","Third party","Unresolved"]) {
      const rows = state.inventory.filter(r => r.kind === kind);
      const section = node("details");
      section.append(node("summary", kind + " · " + rows.length));
      for (const r of rows) section.append(node("p", (r.enabled ? "Enabled" : "Disabled") + " · " + r.name + (r.error ? " · " + r.error : "")));
      body.append(section);
    }
  }
  $("find-project").oninput = $("show").onchange = () => state && render();
  $("refresh").onclick = () => call("refresh");
  $("update").onclick = () => call("client", {ids:[...selected].filter(u => state.items.find(i => i.uid === u).client.pending)});
  $("package").onclick = packages;
  $("mark").onclick = mark;
  $("reconcile").onclick = reconcile;
  $("inventory").onclick = inventory;
  $("undo").onclick = () => call("undo");
  $("packages").onclick = () => call("packages");
  $("logs").onclick = () => call("logs");
  $("history").onclick = history;
  call("refresh");
})();
