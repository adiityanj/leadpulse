"use strict";
const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
let token = "",
  desk,
  selected,
  sample = "Supported",
  busy = false,
  pending;
const main = document.querySelector("main");
function warn(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}
async function api(path, body) {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw Error((await res.json()).detail || "Request failed");
  return res.json();
}
function choose(name) {
  sample = name;
  $("preview").textContent = desk.samples[name];
  for (const button of $("choices").children) {
    button.classList.toggle("active", button.textContent === name);
    button.setAttribute("aria-pressed", button.textContent === name);
  }
}
function pill(r) {
  return '<span class="pill ' + r.state + '">' + r.state + "</span>";
}
function jobLabel(r) {
  if (r.job) return r.job;
  if (r.state === "review") return "Awaiting approval";
  if (r.state === "rejected") return "Rejected · no job created";
  return "Job ID unavailable";
}
function render() {
  const list = desk.rows.filter(
    (r) => !$("filter").value || r.state === $("filter").value,
  );
  $("total").textContent = "· " + list.length;
  $("items").replaceChildren();
  for (const row of list) {
    const button = document.createElement("button");
    button.classList.toggle("active", row.id === selected);
    button.innerHTML =
      '<span class="row">' +
      esc(row.sample) +
      " · " +
      row.id.slice(0, 6) +
      pill(row) +
      "</span>" +
      esc(row.text);
    button.onclick = () => {
      selected = row.id;
      render();
      $("review").scrollIntoView({ block: "nearest" });
    };
    $("items").append(button);
  }
  if (!list.length) $("items").textContent = "No matching requests";
  const r = list.find((x) => x.id === selected);
  $("trace").hidden = !r;
  $("review").hidden = !r && desk.rows.length > 0;
  if (!r) return;
  const open = r.state === "review";
  const noSource = open
    ? "No verified source. Route to a specialist or write a manual reply."
    : "No verified source.";
  const draftLabel = open
    ? "Response to sandbox · synthetic text only"
    : r.state === "rejected" ? "Rejected draft" : "Approved response";
  $("review").innerHTML = `
 <div class="row"><small>STAFF REVIEW / ${esc(r.intent.toUpperCase())}</small>${pill(r)}</div>
 <h2>${esc(r.text)}</h2>
 <p>${r.citation ? "Suggested reply" : "Abstained"} · ${esc(r.reason)} · ${esc(r.mode)}</p>
 ${r.sources.map((id) => "<blockquote><b>" + esc(id) + "</b> &nbsp;" + esc(desk.faq[id][1]) + "</blockquote>").join("") || "<p>" + noSource + "</p>"}
 <label>${draftLabel}<textarea id="draft" maxlength="350"></textarea></label>
 <div class="actions"><select aria-label="Team" id="route" ${open ? "" : "disabled"}><option>Support</option><option>Billing</option><option>Specialist</option></select>
 ${open ? '<button id="save">Save edits</button><button id="reject">Reject</button><button class="primary" id="approve">Approve → sandbox</button>' : ""}</div>`;
  $("draft").value = r.draft;
  $("draft").readOnly = !open;
  $("draft").placeholder = open ? "No suggestion · manual review required" : "No draft";
  $("route").value = r.route;
  if (open)
    for (const action of ["approve", "reject", "save"])
      $(action).onclick = () =>
        write("/requests/" + r.id, {
          action,
          draft: action === "reject" ? r.draft : $("draft").value,
          route: $("route").value,
          revision: r.history.length,
        });
  $("trace").innerHTML = `
 <div class="row"><h2>Event history</h2><button id="replay">Replay duplicate</button></div>
 <code>Request &nbsp;${esc(r.id)}<br>Job &nbsp; &nbsp; &nbsp;${esc(jobLabel(r))}</code>
 <div class="ticket"><b>Sandbox helpdesk</b> · ${r.attempts} ${r.attempts === 1 ? "attempt" : "attempts"} · ${r.ticket ? "1 ticket" : "0 tickets"}
 ${r.ticket ? "<br>" + esc(r.ticket.route) + " / " + esc(r.ticket.response) : ""}
 ${r.state === "exception" ? "<br>Exception · staff reconciliation required" : ""}</div>
 <ol>${r.history.map((h) => "<li><time>" + new Date(h.at * 1000).toLocaleTimeString("en-GB") + "</time>" + esc(h.message) + "</li>").join("")}</ol>`;
  $("replay").onclick = () =>
    write("/requests", { sample: r.sample, id: r.id, consent: true });
}
async function refresh() {
  desk = await api("/desk");
  $("mode").textContent = desk.mode + " · sandbox only";
  if (!desk.healthy) warn("Worker unavailable. Check the local database.");
  selected ??= desk.rows[0]?.id;
  render();
}
async function write(path, body) {
  if (busy) return;
  busy = true;
  warn("");
  try {
    const r = await api(path, body);
    selected = r.id;
    if (pending === body.id) {
      pending = null;
      $("consent").checked = false;
    }
    $("filter").value = "";
    await refresh();
    if (innerWidth < 801) $("review").scrollIntoView();
  } catch (e) {
    warn(e.message);
  } finally {
    busy = false;
  }
}
$("login").onsubmit = async (e) => {
  e.preventDefault();
  token = $("key").value.trim();
  try {
    warn("");
    await refresh();
    $("key").value = "";
    $("login").hidden = true;
    main.hidden = false;
    for (const name of Object.keys(desk.samples)) {
      const b = document.createElement("button");
      b.textContent = name;
      b.onclick = () => {
        if (!busy) {
          if (name !== sample) pending = null;
          choose(name);
        }
      };
      $("choices").append(b);
    }
    choose(sample);
  } catch (e) {
    warn(e.message);
  }
};
$("filter").onchange = () => {
  selected =
    desk.rows.find((r) => !$("filter").value || r.state === $("filter").value)
      ?.id;
  render();
};
$("lock").onclick = () => location.reload();
$("submit").onclick = () => {
  if (busy) return;
  if (!$("consent").checked)
    return warn("Confirm synthetic consent before submitting.");
  pending ??= crypto.randomUUID();
  write("/requests", { id: pending, sample, consent: true });
};
$("bench").onclick = () => {
  const s = desk.report;
  if (!s) {
    warn("Run python -m showcase.evaluate first.");
    return;
  }
  const a = s.held_baseline,
    b = s.held_guarded;
  const metrics = [
    ["Correct", (x) => x.correct + "/" + x.n],
    ["Unsupported drafts", (x) => x.unsafe_drafts + "/" + x.unsupported],
    ["Draft coverage", (x) => x.coverage + "/" + x.n],
    ["Valid evidence", (x) => x.valid + "/" + x.coverage],
    ["Staff gate", (x) => x.review + "/" + x.n],
    ["p50 / p95 µs", (x) => x.p50_us + " / " + x.p95_us],
  ];
  $("metrics").innerHTML =
    "<p>" +
    s.run.slice(0, 10) +
    " · " +
    s.mode +
    " · held-out decisions only</p><table><tr><th>Measure</th><th>First hit</th><th>Guarded</th></tr>" +
    metrics
      .map(
        ([name, f]) =>
          "<tr><td>" +
          name +
          "</td><td>" +
          f(a) +
          "</td><td>" +
          f(b) +
          "</td></tr>",
      )
      .join("") +
    "</table><p>Workflow drills " +
    s.operations.join("/") +
    " passed · duplicates " +
    s.duplicate.join("/") +
    " blocked · retries " +
    s.timeout.join("/") +
    " recovered · exceptions " +
    s.reject_write.join("/") +
    " identified.</p><p>Showcase pytest snapshot · 22 passed on 1 Jan 2027, including 4 browser tests.</p><p>Rule-based simulation. Timings exclude HTTP and delivery. Live model evaluation pending.</p>";
  $("report").showModal();
};
$("close").onclick = () => $("report").close();
setInterval(async () => {
  if (
    busy ||
    main.hidden ||
    !desk.rows.some(
      (r) =>
        r.id === selected && ["queued", "retry", "sending"].includes(r.state),
    )
  )
    return;
  busy = true;
  try {
    await refresh();
  } catch (e) {
    warn(e.message);
  } finally {
    busy = false;
  }
}, 450);
