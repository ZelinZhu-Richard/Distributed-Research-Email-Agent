// Outreach desk. Plain DOM, no build step. Text from pages and models is always set as
// text, never as HTML.

const ROUTE = [
  ["found", "Found"],
  ["researched", "Researched"],
  ["assessed", "Good fit"],
  ["selected", "Being written"],
  ["ready", "Written"],
  ["in_drafts", "In Gmail drafts"],
  ["sent", "Sent"],
];
const BRANCHES = [
  ["needs_attention", "Needs you", "warn"],
  ["not_a_fit", "Not a fit"],
  ["dropped", "Dropped"],
  ["bounced", "Bounced", "warn"],
];
const GROUP = {
  sent: "done",
  in_drafts: "done",
  needs_attention: "warn",
  bounced: "warn",
  not_a_fit: "off",
  dropped: "off",
};
const DOING = {
  scan: (t) => `Scanning ${host(t)}`,
  research: (t) => `Reading ${t}'s page`,
  assess: (t) => `Judging the fit for ${t}`,
  compose: (t) => `Writing to ${t}`,
  deliver: (t) => `Delivering to ${t}`,
};
const TRUST = {
  by_hand: "you added it",
  matched: "found on their page",
  unmatched: "found on their page, but it may not be theirs",
};

const view = {
  state: null,
  selected: null,
  filter: null,
  query: "",
  detailKey: null,
  runKey: null,
  counts: {},
  drawn: new Set(),
  wasRunning: false,
  dismissed: null,
  timer: null,
};

const $ = (id) => document.getElementById(id);

// Paper and linen textures (Canvas UI). Optional: without WebGL2 the page keeps flat colors.
const effects = import("/static/effects.js").catch(() => null);
let removePaper = null;

function clearPaper() {
  removePaper?.();
  removePaper = null;
}

function layPaper() {
  const sheet = $("detail").querySelector(".sheet");
  if (!sheet) return;
  effects.then((fx) => {
    if (fx && sheet.isConnected && !removePaper) removePaper = fx.paperSheet(sheet);
  });
}

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "style") {
      for (const [prop, v] of Object.entries(value)) el.style.setProperty(prop, v);
    } else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

async function api(path, body) {
  const options =
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        };
  const response = await fetch(path, options);
  let data = {};
  try {
    data = await response.json();
  } catch {
    // Some errors have no JSON body.
  }
  if (!response.ok) {
    const error = new Error(data.error || `The dashboard answered ${response.status}.`);
    error.data = data;
    error.status = response.status;
    throw error;
  }
  return data;
}

function host(url) {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
}

function safeHref(url) {
  return typeof url === "string" && /^https?:\/\//i.test(url) ? url : null;
}

function when(iso) {
  if (!iso) return "";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(iso));
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function toast(text, bad = false) {
  const el = $("toast");
  el.textContent = text;
  el.style.setProperty("background", bad ? "var(--pencil)" : "var(--ink)");
  el.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.classList.remove("show"), bad ? 6000 : 3200);
}

// Polling

async function refresh() {
  clearTimeout(view.timer);
  let busy = false;
  try {
    view.state = await api("/api/state");
    busy = view.state.run.running;
    render();
    if (view.selected) await loadDetail();
  } catch {
    showNotice(
      "bad",
      "The dashboard server isn't answering",
      ["Start it again with: python -m src.main ui"],
    );
  }
  view.timer = setTimeout(refresh, busy ? 1500 : 8000);
}

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refresh();
});

// Rendering the page

function render() {
  const s = view.state;
  $("whose").textContent = s.setup.profile_name ? `for ${s.setup.profile_name}` : "";
  $("sample").hidden = !s.demo;
  renderRun();
  renderRoute();
  renderNotices();
  renderList();
  if (!view.selected) {
    const first = s.people.find((p) => p.has_email);
    if (first && !location.hash) select(first.id, false);
    else renderWelcome();
  }
}

function activity(s) {
  if (s.run.stopping) return "Finishing what's in progress";
  const job = s.working[0];
  if (job && DOING[job.kind]) return DOING[job.kind](job.target);
  if (!s.run.claude_calls) return "Starting";
  return "Looking for the next step";
}

function renderRun() {
  const s = view.state;
  const run = s.run;
  const key = JSON.stringify([run, s.working, s.demo]);
  if (key === view.runKey) return;
  view.runKey = key;

  if (view.wasRunning && !run.running) {
    const name = run.sample ? "Sample run" : "Run";
    toast(run.error ? `The ${name.toLowerCase()} stopped. See the note above.` : `${name} finished`);
  }
  view.wasRunning = run.running;

  const box = $("run");
  box.replaceChildren();
  if (run.running) {
    box.append(
      h(
        "div",
        { class: "running", role: "status" },
        h("span", { class: "pulse", "aria-hidden": "true" }),
        h("span", { class: "what" }, `${runName(run)}: ${activity(s)}`),
        h("span", { class: "calls" }, plural(run.claude_calls, "Claude call")),
        h(
          "button",
          {
            type: "button",
            disabled: run.stopping,
            onclick: async () => {
              await api("/api/run/stop", {});
              refresh();
            },
          },
          run.stopping ? "Stopping" : "Stop",
        ),
      ),
    );
    return;
  }

  if (s.demo) {
    box.append(
      h(
        "button",
        {
          type: "button",
          class: "primary",
          title: "Plays a scripted run on the sample people. Nothing is fetched or sent.",
          onclick: () => startRun("draft"),
        },
        "Sample run",
      ),
    );
    return;
  }

  const menu = h(
    "div",
    { class: "run-menu", id: "run-menu", hidden: true },
    h(
      "button",
      { type: "button", onclick: () => startRun("preview") },
      "Preview",
      h("small", {}, "Write the emails here. Nothing goes to Gmail."),
    ),
    h(
      "button",
      { type: "button", onclick: () => startRun("draft") },
      "Save to Gmail drafts",
      h("small", {}, "Write the emails and put them in your drafts to review."),
    ),
  );
  const button = h(
    "button",
    {
      type: "button",
      class: "primary",
      "aria-haspopup": "true",
      "aria-expanded": "false",
      "aria-controls": "run-menu",
      onclick: () => {
        const open = menu.hidden;
        menu.hidden = !open;
        button.setAttribute("aria-expanded", String(open));
        if (open) menu.querySelector("button").focus();
      },
    },
    "Run",
  );
  box.append(button, menu);
}

document.addEventListener("click", (event) => {
  const menu = $("run-menu");
  if (menu && !menu.hidden && !$("run").contains(event.target)) menu.hidden = true;
});

document.addEventListener("keydown", (event) => {
  const menu = $("run-menu");
  if (event.key === "Escape" && menu && !menu.hidden) {
    menu.hidden = true;
    $("run").querySelector(".primary")?.focus();
  }
});

function runName(run) {
  if (run.sample) return "Sample run";
  return run.mode === "preview" ? "Preview" : "Run";
}

async function startRun(mode) {
  const menu = $("run-menu");
  if (menu) menu.hidden = true;
  try {
    const run = await api("/api/run", { mode });
    view.dismissed = null;
    toast(`${runName(run)} started`);
  } catch (error) {
    toast(error.message, true);
  }
  refresh();
}

function renderRoute() {
  const s = view.state;
  const counts = {};
  for (const p of s.people) counts[p.status] = (counts[p.status] || 0) + 1;

  const stop = ([status, name, tone], cls) => {
    const n = counts[status] || 0;
    const grew = n > (view.counts[status] || 0) && view.counts[status] !== undefined;
    return h(
      "li",
      {},
      h(
        "button",
        {
          type: "button",
          class: [cls, n ? "has" : "zero", tone || "", grew ? "bump" : ""].join(" ").trim(),
          "aria-pressed": String(view.filter === status),
          onclick: () => {
            view.filter = view.filter === status ? null : status;
            renderRoute();
            renderList();
          },
        },
        cls === "stop" ? h("span", { class: "dot", "aria-hidden": "true" }) : null,
        h("span", { class: "count" }, n),
        h("span", { class: "name" }, name),
      ),
    );
  };

  $("route").replaceChildren(
    h("ol", { class: "line" }, ROUTE.map((r) => stop(r, "stop"))),
    h("ul", { class: "branches" }, BRANCHES.map((b) => stop(b, "branch"))),
  );
  view.counts = counts;
}

function showNotice(tone, title, lines) {
  const el = $("notice");
  el.className = `notice ${tone}`;
  el.replaceChildren(
    h("h2", {}, title),
    h("ul", {}, lines.map((line) => h("li", {}, line))),
  );
  el.hidden = false;
}

function renderNotices() {
  const s = view.state;
  const el = $("notice");
  const run = s.run;
  if (run.error && !run.running && view.dismissed !== run.finished_at) {
    showNotice("bad", "The last run stopped", [run.error]);
    el.append(
      h(
        "button",
        {
          type: "button",
          class: "quiet",
          onclick: () => {
            view.dismissed = run.finished_at;
            renderNotices();
          },
        },
        "Dismiss",
      ),
    );
    return;
  }
  const missing = [];
  if (!s.demo) {
    if (s.setup.profile_error) missing.push(s.setup.profile_error);
    if (!s.setup.claude) missing.push("Add your Claude API key to .env as RA_ANTHROPIC_API_KEY.");
    if (!s.setup.gmail) {
      missing.push(
        "To save drafts, add RA_GMAIL_ADDRESS and RA_GMAIL_APP_PASSWORD to .env. Previews work without them.",
      );
    }
  }
  const pageErrors = s.page_errors.map((e) => `Couldn't scan ${e.url}: ${e.error}`);
  if (missing.length) {
    showNotice("", "Before your first run", [...missing, "Then restart the dashboard.", ...pageErrors]);
  } else if (pageErrors.length) {
    showNotice("bad", "A page couldn't be scanned", pageErrors);
  } else {
    el.hidden = true;
  }
}

function renderList() {
  const s = view.state;
  const query = view.query.trim().toLowerCase();
  const people = s.people.filter(
    (p) =>
      (!view.filter || p.status === view.filter) &&
      (!query || `${p.name} ${p.org}`.toLowerCase().includes(query)),
  );
  const filter = $("filter");
  filter.hidden = !view.filter;
  filter.textContent = "Show everyone";

  const list = $("list");
  if (!people.length) {
    list.replaceChildren(
      h("li", { class: "empty" }, s.people.length ? "Nobody matches." : "Nobody on your list yet."),
    );
    return;
  }
  list.replaceChildren(
    ...people.map((p) =>
      h(
        "li",
        {},
        h(
          "button",
          {
            type: "button",
            class: `person g-${GROUP[p.status] || "wait"}`,
            "aria-current": String(p.id === view.selected),
            onclick: () => select(p.id),
          },
          h("span", { class: "mark", "aria-hidden": "true" }),
          h("span", { class: "who" }, p.name),
          h("span", { class: "fit", title: p.fit ? `Fit ${p.fit} of 10` : null }, p.fit ?? ""),
          h("span", { class: "org" }, p.org),
          h("span", { class: "state" }, s.labels[p.status]),
        ),
      ),
    ),
  );
}

$("search").addEventListener("input", (event) => {
  view.query = event.target.value;
  renderList();
});

$("filter").addEventListener("click", () => {
  view.filter = null;
  renderRoute();
  renderList();
});

// One person

function select(id, push = true) {
  closeSource();
  view.selected = id;
  view.detailKey = null;
  if (push) history.replaceState(null, "", id ? `#${id}` : location.pathname);
  renderList();
  if (id) loadDetail();
  else renderWelcome();
}

async function loadDetail() {
  const id = view.selected;
  try {
    const person = await api(`/api/people/${id}`);
    if (id !== view.selected) return;
    const key = JSON.stringify(person);
    if (key === view.detailKey) return;
    view.detailKey = key;
    renderDetail(person);
  } catch (error) {
    if (error.status === 404) select(null);
  }
}

function renderWelcome() {
  clearPaper();
  $("detail").replaceChildren(
    h(
      "div",
      { class: "welcome" },
      h("h2", {}, "Who would you like to write to?"),
      h(
        "p",
        {},
        "The agent reads each person's page, checks they fit one of your goals, and writes a " +
          "short email in which every claim quotes a source. You read each one before it goes out.",
      ),
      h(
        "ol",
        { class: "steps" },
        h(
          "li",
          {},
          h("div", {}, h("strong", {}, "Add people"), h("span", {}, "Add someone yourself, or scan a faculty list or team page.")),
        ),
        h(
          "li",
          {},
          h("div", {}, h("strong", {}, "Run"), h("span", {}, "Preview writes the emails here. Saving to Gmail drafts puts them in your drafts.")),
        ),
        h(
          "li",
          {},
          h("div", {}, h("strong", {}, "Read, then send"), h("span", {}, "Open a person to see their email and the source of every claim. Send it from Gmail.")),
        ),
      ),
      h(
        "div",
        { class: "buttons" },
        h("button", { type: "button", class: "primary", onclick: () => openDialog("add") }, "Add a person"),
        h("button", { type: "button", onclick: () => openDialog("scan") }, "Scan a page"),
      ),
    ),
  );
}

function goalText(kind, id) {
  const goal = (view.state.kinds[kind] || []).find((g) => g.id === id);
  return goal ? goal.want : id;
}

function renderDetail(p) {
  const s = view.state;
  const group = GROUP[p.status] || "wait";
  const pageHref = safeHref(p.url);

  const actions = [];
  const problems = p.message?.problems || [];
  if (p.status === "needs_attention" && problems.length) {
    actions.push(
      h(
        "button",
        {
          type: "button",
          class: "primary",
          onclick: () => act(`/api/people/${p.id}/draft-anyway`, {}, "It goes to your Gmail drafts on the next run. Fix it there before sending."),
        },
        "Put in Gmail drafts anyway",
      ),
    );
  }
  if (p.status === "needs_attention" || p.status === "not_a_fit") {
    actions.push(
      h(
        "button",
        { type: "button", onclick: () => act(`/api/people/${p.id}/retry`, {}, `${p.name} will be redone on the next run.`) },
        "Start over",
      ),
    );
  }
  if (p.status !== "dropped") {
    actions.push(
      h(
        "button",
        {
          type: "button",
          class: "danger",
          onclick: () => {
            if (confirm(`Never contact ${p.name}? They won't be written to again.`)) {
              act(`/api/people/${p.id}/drop`, {}, `${p.name} won't be contacted.`);
            }
          },
        },
        "Never contact",
      ),
    );
  }

  const facts = [];
  const fact = (term, ...detail) => facts.push(h("dt", {}, term), h("dd", {}, ...detail));
  const reason =
    p.status_reason && p.status_reason !== p.fit_reason && !problems.length ? p.status_reason : null;
  fact(
    "Status",
    h("span", { class: group === "done" ? "status-done" : group === "warn" ? "status-warn" : "" }, s.labels[p.status]),
    reason ? `. ${reason}` : "",
  );
  if (p.fit) fact("Fit", h("span", { class: "score" }, `${p.fit}/10`), p.fit_reason || "");
  else if (p.added_by_hand && !p.message) fact("Fit", "People you add yourself skip the fit score.");
  fact("Email", p.email ? `${p.email}, ${TRUST[p.email_trust] || "found"}` : "Not found yet");
  if (pageHref) fact("Their page", h("a", { href: pageHref, target: "_blank", rel: "noopener noreferrer" }, host(pageHref)));
  if (p.notes) fact("Your notes", p.notes);

  clearPaper();
  $("detail").replaceChildren(
    h(
      "div",
      { class: "head" },
      h(
        "div",
        {},
        h("h2", {}, p.name),
        h("p", { class: "role" }, [p.title, p.org].filter(Boolean).join(", ")),
      ),
      h("div", { class: "actions" }, actions),
    ),
    h("dl", { class: "facts" }, facts),
    p.message ? renderLetter(p) : renderWaiting(p),
  );
  layPaper();
  requestAnimationFrame(placeNotes);
}

function renderWaiting(p) {
  const l = view.state.limits;
  const text = {
    found: "The next run reads their page and finds what they work on.",
    researched: "The next run judges whether they fit one of your goals.",
    assessed: `A good fit, waiting for a slot. You write to at most ${plural(l.per_day, "person")} a day, and ${l.per_org} per organization every ${l.org_window_days} days.`,
    selected: "Being written now.",
    not_a_fit: "Not a fit, so nothing was written. Start over if you think that's wrong.",
    needs_attention: "Something went wrong before an email was written. Start over to try again.",
    dropped: "You dropped them. They won't be contacted.",
    bounced: "The email bounced.",
  }[p.status];
  return h("div", { class: "waiting" }, h("p", {}, text || "Nothing written yet."));
}

// The letter, with each claim highlighted and its source in the margin

function flagsIn(problems) {
  const flags = [];
  for (const problem of problems) {
    const numbers = problem.match(/numbers aren't in any source: (.+)\.$/);
    if (numbers) flags.push(...numbers[1].split(", "));
    const phrase = problem.match(/Don't use the phrase '(.+)'\.$/);
    if (phrase) flags.push(phrase[1]);
  }
  return flags.filter(Boolean);
}

function withFlags(text, flags) {
  if (!flags.length) return [text];
  const escaped = flags.map((f) => f.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const pattern = new RegExp(`(${escaped.join("|")})`, "gi");
  return text
    .split(pattern)
    .map((part, i) => (i % 2 ? h("span", { class: "flag", title: "Failed a check" }, part) : part));
}

function sourceOf(claim, p) {
  const source = p.sources[claim.source_id];
  if (!source) return "Source";
  const href = safeHref(source.url);
  return href ? `${source.label}, ${host(href)}` : source.label;
}

function renderLetter(p) {
  const m = p.message;
  const body = m.body;
  const flags = flagsIn(m.problems);

  const ranges = [];
  for (const claim of m.claims) {
    let at = body.indexOf(claim.text);
    if (at < 0) at = body.toLowerCase().indexOf(claim.text.toLowerCase());
    const end = at + claim.text.length;
    if (at < 0 || ranges.some((r) => at < r.end && end > r.start)) continue;
    ranges.push({ start: at, end, claim });
  }
  ranges.sort((a, b) => a.start - b.start);
  const placed = new Set(ranges.map((r) => r.claim));
  const loose = m.claims.filter((c) => !placed.has(c));

  const text = [];
  let pos = 0;
  ranges.forEach((r, i) => {
    const n = i + 1;
    text.push(...withFlags(body.slice(pos, r.start), flags));
    text.push(
      h(
        "mark",
        {
          class: "claim",
          id: `claim-${n}`,
          tabindex: "0",
          dataset: { n },
          "aria-describedby": `note-${n}`,
          style: { "--i": String(i) },
          onkeydown: (event) => {
            if (event.key === "Enter") openSource(r.claim.source_id, n);
          },
        },
        body.slice(r.start, r.end),
      ),
      h("sup", { class: "ref", "aria-hidden": "true" }, n),
    );
    pos = r.end;
  });
  text.push(...withFlags(body.slice(pos), flags));

  const ordered = [...ranges.map((r) => r.claim), ...loose];
  view.letter = { person: p, ordered };
  const notes = ordered.map((claim, i) =>
    h(
      "li",
      {
        class: "note",
        id: `note-${i + 1}`,
        dataset: { n: i + 1 },
        tabindex: "0",
        role: "button",
        "aria-label": `Show quote ${i + 1} in ${sourceOf(claim, p)}`,
        onclick: () => openSource(claim.source_id, i + 1),
        onkeydown: (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            openSource(claim.source_id, i + 1);
          }
        },
      },
      h("span", { class: "num" }, i + 1),
      h("span", { class: "from" }, sourceOf(claim, p)),
      h("blockquote", {}, `\u201c${claim.quote}\u201d`),
    ),
  );

  const drawKey = `${p.id}:${m.written_at}`;
  const draw = !view.drawn.has(drawKey);
  view.drawn.add(drawKey);

  const stamp = postmark(p.delivery);
  return h(
    "div",
    { class: "letter" },
    h(
      "div",
      { class: "page" },
      h(
        "article",
        {
          class: ["sheet", draw ? "drawing" : "", stamp ? "stamped" : ""].join(" ").trim(),
          "aria-label": `Email to ${p.name}`,
        },
        stamp,
        m.problems.length
          ? h(
              "div",
              { class: "held" },
              h("strong", {}, "Held back: it failed a check"),
              h("ul", {}, m.problems.map((x) => h("li", {}, x))),
            )
          : null,
        h(
          "dl",
          { class: "envelope" },
          h("dt", {}, "To"),
          h("dd", {}, p.email ? `${p.name} <${p.email}>` : `${p.name}, no address yet`),
          h("dt", {}, "Subject"),
          h("dd", { class: "subject" }, m.subject),
        ),
        h("p", { class: "body" }, text),
        view.state.setup.sign_off
          ? h("p", { class: "body signoff", title: "Added when it's sent" }, view.state.setup.sign_off)
          : null,
        h("p", { class: stamp ? "sent-note visually-hidden" : "sent-note" }, deliveryNote(p)),
      ),
      renderChecks(m.checks),
    ),
    h(
      "aside",
      { "aria-label": "Why this email, and its sources" },
      h(
        "dl",
        { class: "plan" },
        h("dt", {}, "Goal"),
        h("dd", {}, goalText(p.kind, m.goal)),
        h("dt", {}, "Angle"),
        h("dd", {}, m.angle),
        h("dt", {}, "Ask"),
        h("dd", {}, m.ask),
      ),
      h("h3", { class: "margin-title" }, "Each highlight quotes its source"),
      h("ol", { class: "margin" }, notes),
    ),
  );
}

function deliveryNote(p) {
  const d = p.delivery;
  if (d && d.status === "done") {
    return d.route === "auto" ? `Sent ${when(d.started_at)}.` : `Saved to your Gmail drafts ${when(d.started_at)}.`;
  }
  if (d && (d.status === "started" || d.status === "unknown")) {
    return "Delivery was interrupted. Check your Sent folder before starting over.";
  }
  if (d && d.status === "failed") return "Delivery failed.";
  if (p.status === "ready") return `Written ${when(p.message.written_at)}. It goes to your Gmail drafts on the next run.`;
  return `Written ${when(p.message.written_at)}.`;
}

const CHECK_MARK = { passed: "✓", failed: "✗", skipped: "–" };

function renderChecks(checks) {
  if (!checks?.length) return null;
  return h(
    "section",
    { class: "checks", "aria-labelledby": "checks-title" },
    h("h3", { id: "checks-title" }, "How it was checked"),
    h(
      "ul",
      {},
      checks.map((c) =>
        h(
          "li",
          { class: `check ${c.state}`, title: c.detail || null },
          h("span", { class: "tick", "aria-hidden": "true" }, CHECK_MARK[c.state]),
          h("span", { class: "visually-hidden" }, `${c.state}: `),
          h("span", {}, c.label),
          c.state === "skipped" ? h("small", {}, "Runs once every other check passes") : null,
        ),
      ),
    ),
  );
}

const SVG = "http://www.w3.org/2000/svg";

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  for (const c of children) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}

function postmark(d) {
  if (!d || d.status !== "done") return null;
  const sent = d.route === "auto";
  const day = d.started_at
    ? new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(new Date(d.started_at))
    : "";
  const label = sent ? `Sent ${day}` : `Saved to Gmail drafts ${day}`;
  const wave = (y) => `M4 ${y} q9 -5 18 0 t18 0 t18 0 t18 0`;
  return svg(
    "svg",
    {
      class: `postmark ${sent ? "is-sent" : "is-draft"}`,
      viewBox: "0 0 190 120",
      role: "img",
      "aria-label": label,
    },
    svg("path", { d: wave(44) }),
    svg("path", { d: wave(60) }),
    svg("path", { d: wave(76) }),
    svg("circle", { cx: "128", cy: "60", r: "52" }),
    svg("circle", { cx: "128", cy: "60", r: "44", class: "thin" }),
    svg("text", { x: "128", y: "58", class: "big" }, sent ? "SENT" : "DRAFT"),
    svg("text", { x: "128", y: "80", class: "small" }, day.toUpperCase()),
  );
}

// The source drawer: the whole page or profile a claim quotes, with every quote highlighted.

function openSource(sourceId, n) {
  const letter = view.letter;
  const source = letter?.person.sources[sourceId];
  if (!source) return;
  const text = source.text;
  const quotes = [];
  letter.ordered.forEach((claim, i) => {
    if (claim.source_id !== sourceId) return;
    let at = text.indexOf(claim.quote);
    if (at < 0) at = text.toLowerCase().indexOf(claim.quote.toLowerCase());
    const end = at + claim.quote.length;
    if (at < 0 || quotes.some((q) => at < q.end && end > q.start)) return;
    quotes.push({ start: at, end, n: i + 1 });
  });
  quotes.sort((a, b) => a.start - b.start);
  const parts = [];
  let pos = 0;
  for (const q of quotes) {
    parts.push(text.slice(pos, q.start));
    parts.push(
      h(
        "mark",
        { class: `quote${q.n === n ? " lit" : ""}`, id: `quote-${q.n}` },
        text.slice(q.start, q.end),
      ),
      h("sup", { class: "ref", "aria-hidden": "true" }, q.n),
    );
    pos = q.end;
  }
  parts.push(text.slice(pos));

  const href = safeHref(source.url);
  const drawer = $("drawer");
  view.drawerReturn = document.activeElement;
  drawer.replaceChildren(
    h(
      "header",
      {},
      h(
        "div",
        {},
        h("h2", { id: "drawer-title" }, source.label),
        href
          ? h("a", { href, target: "_blank", rel: "noopener noreferrer" }, host(href) + new URL(href).pathname)
          : h("p", { class: "where" }, "From profile.yaml"),
      ),
      h("button", { type: "button", onclick: closeSource }, "Close"),
    ),
    h("p", { class: "lead" }, quotes.length === 1 ? "The quote in context" : "Each quote in context"),
    h("div", { class: "source-text" }, parts),
  );
  drawer.hidden = false;
  requestAnimationFrame(() => {
    drawer.classList.add("open");
    drawer.querySelector("header button").focus();
    $(`quote-${n}`)?.scrollIntoView({ block: "center" });
  });
}

function closeSource() {
  const drawer = $("drawer");
  if (drawer.hidden) return;
  drawer.classList.remove("open");
  drawer.hidden = true;
  view.drawerReturn?.focus?.();
}

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeSource();
});

function placeNotes() {
  const margin = document.querySelector(".margin");
  if (!margin) return;
  const notes = [...margin.children];
  if (!matchMedia("(min-width: 1181px)").matches) {
    for (const note of notes) note.style.removeProperty("top");
    margin.style.removeProperty("height");
    return;
  }
  const base = margin.getBoundingClientRect().top;
  let floor = 0;
  for (const note of notes) {
    const mark = $(`claim-${note.dataset.n}`);
    const want = mark ? mark.getBoundingClientRect().top - base - 3 : floor;
    const top = Math.max(want, floor);
    note.style.setProperty("top", `${top}px`);
    floor = top + note.offsetHeight + 14;
  }
  margin.style.setProperty("height", `${floor}px`);
}

window.addEventListener("resize", () => requestAnimationFrame(placeNotes));
document.fonts?.ready.then(() => requestAnimationFrame(placeNotes));

function light(event, on) {
  const target = event.target.closest?.(".claim, .note");
  if (!target) return;
  const n = target.dataset.n;
  for (const el of document.querySelectorAll(`[data-n="${n}"]`)) el.classList.toggle("lit", on);
}

$("detail").addEventListener("mouseover", (e) => light(e, true));
$("detail").addEventListener("mouseout", (e) => light(e, false));
$("detail").addEventListener("focusin", (e) => light(e, true));
$("detail").addEventListener("focusout", (e) => light(e, false));

async function act(path, body, done) {
  try {
    await api(path, body);
    toast(done);
  } catch (error) {
    if (error.data?.confirm === "not_sent") {
      if (confirm(`${error.message} If it isn't in your Gmail Sent folder, start over anyway?`)) {
        return act(path, { not_sent: true }, done);
      }
      return;
    }
    toast(error.message, true);
  }
  view.detailKey = null;
  refresh();
}

// Dialogs

function fillKinds(form) {
  const kinds = Object.keys(view.state?.kinds || {});
  const select = form.elements.kind;
  const current = select.value;
  select.replaceChildren(...kinds.map((k) => h("option", { value: k }, k[0].toUpperCase() + k.slice(1))));
  if (kinds.includes(current)) select.value = current;
  if (form.elements.goal) fillGoals(form);
}

function fillGoals(form) {
  const goals = view.state?.kinds[form.elements.kind.value] || [];
  form.elements.goal.replaceChildren(
    h("option", { value: "" }, "Let the agent choose"),
    ...goals.map((g) => h("option", { value: g.id }, g.want)),
  );
}

function openDialog(which) {
  const dialog = $(`${which}-dialog`);
  const form = dialog.querySelector("form");
  form.reset();
  form.querySelector(".form-error").textContent = "";
  fillKinds(form);
  dialog.showModal();
  form.querySelector("input").focus();
}

$("open-add").addEventListener("click", () => openDialog("add"));
$("open-scan").addEventListener("click", () => openDialog("scan"));
$("add-form").elements.kind.addEventListener("change", () => fillGoals($("add-form")));

for (const button of document.querySelectorAll("[data-close]")) {
  button.addEventListener("click", () => button.closest("dialog").close());
}

function handle(formId, path, done) {
  const form = $(formId);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    const submit = form.querySelector('[type="submit"]');
    submit.disabled = true;
    try {
      const result = await api(path, values);
      form.closest("dialog").close();
      toast(done(values, result));
      refresh();
    } catch (error) {
      form.querySelector(".form-error").textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
}

handle("add-form", "/api/people", (v, r) =>
  r.added ? `Added ${v.name}. The next run reads their page.` : `${v.name} is already on your list.`,
);
handle("scan-form", "/api/scan", () => "Page queued. Run to find the people on it.");

// Start

if (location.hash.length > 1) view.selected = location.hash.slice(1);
effects.then((fx) => fx?.linenDesk());
refresh();
