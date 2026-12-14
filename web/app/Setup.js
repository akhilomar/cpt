"use client";
import { useState } from "react";

const REPO = process.env.NEXT_PUBLIC_REPO || "akhilomar/cpt"; // set by the Pages workflow to the repo it builds from
const REPO_NAME = REPO.split("/")[1];
const MORE_ROLES = ["data analyst", "data scientist", "machine learning engineer", "backend engineer",
  "software engineer", "devops engineer", "business analyst", "product manager"];
const TOPIC_OK = /^[-_A-Za-z0-9]{1,64}$/; // ntfy's topic rule

const list = (xs) => `[${xs.map((x) => JSON.stringify(x)).join(", ")}]`; // JSON strings are valid YAML
const toggle = (set, x) => { const s = new Set(set); s.has(x) ? s.delete(x) : s.add(x); return s; };

export default function Setup({ companies, defaultRoles }) {
  const [topic, setTopic] = useState("");
  const [testMsg, setTestMsg] = useState("");
  const [picked, setPicked] = useState(new Set(companies));
  const [filter, setFilter] = useState("");
  const [roles, setRoles] = useState(new Set(defaultRoles));
  const [custom, setCustom] = useState("");
  const [user, setUser] = useState("");

  const topicOk = TOPIC_OK.test(topic);
  const allRoles = [...new Set([...defaultRoles, ...MORE_ROLES, ...roles])];
  const profile = "# Made by the setup page. Delete this file to watch every company for the default roles.\n"
    + (picked.size < companies.length ? `companies: ${list([...picked])}\n` : "")
    + `roles: ${list([...roles])}\n`;
  const ready = topicOk && picked.size > 0 && roles.size > 0 && user.trim();
  const link = (href, text) => ready
    ? <a className="btn primary" href={href} target="_blank" rel="noreferrer">{text}</a>
    : <span className="btn" aria-disabled="true" style={{ opacity: 0.5, cursor: "not-allowed" }}>{text}</span>;
  const mine = `https://github.com/${user.trim()}/${REPO_NAME}`;

  async function sendTest() {
    setTestMsg("Sending...");
    try {
      const r = await fetch(`https://ntfy.sh/${topic}`, { method: "POST", body: "Test from the job watcher setup page" });
      setTestMsg(r.ok ? "Sent. Did your phone get it?" : `ntfy answered ${r.status}`);
    } catch {
      setTestMsg("Could not reach ntfy.sh");
    }
  }

  function addCustom(e) {
    e.preventDefault();
    const role = custom.trim().toLowerCase();
    if (role) setRoles(new Set(roles).add(role));
    setCustom("");
  }

  return (
    <main>
      <h1>Job watcher setup</h1>
      <p className="hint">
        The watcher checks company career pages a few times a day and sends a phone notification when a new job
        matching your roles is posted in India. It runs free on GitHub, in your own copy of the project.
        Fill in the 4 steps below. Nothing you type leaves this page.
      </p>

      <section>
        <h2>1. Your notification channel</h2>
        <p className="hint">
          Install the free <b>ntfy</b> app (
          <a href="https://play.google.com/store/apps/details?id=io.heckel.ntfy" target="_blank" rel="noreferrer">Google Play</a>
          {" · "}
          <a href="https://apps.apple.com/app/ntfy/id1625396347" target="_blank" rel="noreferrer">App Store</a>
          {" · "}
          <a href="https://ntfy.sh/app" target="_blank" rel="noreferrer">web</a>
          ), tap <b>+</b> and subscribe to a topic name. Anyone who knows the name can read it, so make it hard to guess.
        </p>
        <input type="text" placeholder="e.g. jobs-4f9c2a7e1b0d83a6c5e2" value={topic} onChange={(e) => setTopic(e.target.value.trim())} />
        <div className="row">
          <button onClick={() => setTopic(`jobs-${crypto.randomUUID().replaceAll("-", "").slice(0, 20)}`)}>Make one for me</button>
          <button disabled={!topicOk} onClick={sendTest}>Send a test notification</button>
          {topic && !topicOk && <span className="err">Use only letters, numbers, - and _</span>}
          {testMsg && <span className="ok">{testMsg}</span>}
        </div>
      </section>

      <section>
        <h2>2. Companies</h2>
        <p className="hint">Untick the ones you don't care about. {picked.size} of {companies.length} selected.</p>
        <input type="text" placeholder="Search companies" value={filter} onChange={(e) => setFilter(e.target.value)} />
        <div className="row">
          <button onClick={() => setPicked(new Set(companies))}>Select all</button>
          <button onClick={() => setPicked(new Set())}>Clear</button>
        </div>
        <div className="grid">
          {companies.filter((c) => c.toLowerCase().includes(filter.toLowerCase())).map((c) => (
            <label key={c}>
              <input type="checkbox" checked={picked.has(c)} onChange={() => setPicked(toggle(picked, c))} /> {c}
            </label>
          ))}
        </div>
      </section>

      <section>
        <h2>3. Roles you want</h2>
        <p className="hint">
          A job is sent when its title contains one of these (seniority words like "Senior" are ignored).
          Close spellings show up in a weekly near-miss report instead.
        </p>
        <div className="row">
          {allRoles.map((r) => (
            <button key={r} className={`chip ${roles.has(r) ? "on" : ""}`} onClick={() => setRoles(toggle(roles, r))}>
              {roles.has(r) ? "✓ " : ""}{r}
            </button>
          ))}
        </div>
        <form className="row" onSubmit={addCustom}>
          <input type="text" style={{ flex: 1 }} placeholder="Add another job title" value={custom} onChange={(e) => setCustom(e.target.value)} />
          <button>Add</button>
        </form>
      </section>

      <section>
        <h2>4. Turn it on in GitHub</h2>
        <p className="hint">
          The watcher runs on GitHub for free, in your own copy of this project. You need a free{" "}
          <a href="https://github.com/signup" target="_blank" rel="noreferrer">GitHub account</a>. Sign in, type your
          username below, then press the 5 buttons in order. Each one opens the right GitHub page in a new tab.
        </p>
        <input type="text" placeholder="Your GitHub username" value={user} onChange={(e) => setUser(e.target.value)} />
        {!ready && <p className="err">Finish steps 1 to 3 and enter your username to switch on the buttons.</p>}
        <ol>
          <li>
            <b>Make your own copy.</b> {link(`https://github.com/${REPO}/fork`, "Copy the project")}{" "}
            On the page that opens, press <b>Create fork</b>. This creates github.com/{user.trim() || "you"}/{REPO_NAME}.
          </li>
          <li>
            <b>Tell it where to send alerts.</b> {link(`${mine}/settings/secrets/actions/new`, "Save your channel")}{" "}
            Fill in Name: <code>NTFY_TOPIC</code> <button onClick={() => navigator.clipboard.writeText("NTFY_TOPIC")}>Copy</button>{" "}
            and Secret: <code>{topic || "your channel"}</code>{" "}
            <button onClick={() => navigator.clipboard.writeText(topic)} disabled={!topic}>Copy</button>,
            then press <b>Add secret</b>. GitHub keeps it hidden; it is never in the code.
          </li>
          <li>
            <b>Save your companies and roles.</b>{" "}
            {link(`${mine}/new/main?filename=config/profile.yaml&value=${encodeURIComponent(profile)}`, "Save your choices")}{" "}
            A file is already filled in from steps 2 and 3. Scroll down and press <b>Commit changes</b> (twice, if GitHub asks again).
          </li>
          <li>
            <b>Allow it to run by itself.</b> {link(`${mine}/actions`, "Switch on the schedule")}{" "}
            GitHub pauses automatic runs in copies. Press <b>I understand my workflows, go ahead and enable them</b>.
          </li>
          <li>
            <b>Test it.</b> {link(`${mine}/actions/workflows/watch.yml`, "Run it once")}{" "}
            Press <b>Run workflow</b>, then the green <b>Run workflow</b> button. After that it checks every 30 minutes.
            The first check of a company only learns its current jobs, so alerts start with jobs posted after that.
          </li>
        </ol>
        <p className="hint">
          Done. Leave the ntfy app installed and subscribed to your channel; nothing else needs to stay open.
        </p>
      </section>
    </main>
  );
}
