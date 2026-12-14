import { readFileSync } from "node:fs";
import { join } from "node:path";
import Setup from "./Setup";

// Read at build time from the repo's own config, so the page always lists what the watcher can watch.
const read = (file) => readFileSync(join(process.cwd(), "..", "config", file), "utf8");

// shortcut: regex, not a YAML parser; fine for companies.yaml's two entry styles, use the yaml package if it grows.
function companyNames(text) {
  const names = (text.split(/^companies:/m)[1] || "")
    .split(/^  - /m)
    .slice(1)
    .map((entry) => entry.replace(/^\s*#.*$/gm, "").replace(/\s#.*$/gm, ""))
    .filter((entry) => !/enabled:\s*false/.test(entry))
    .map((entry) => entry.match(/name:\s*([^,}\n]+)/)[1].trim().replace(/^["']|["']$/g, ""));
  if (names.length < 5) throw new Error(`companies.yaml: read only ${names.length} companies`);
  return names.sort((a, b) => a.localeCompare(b));
}

const roles = read("roles.yaml").match(/^synonyms:\s*\[([^\]]*)\]/m)[1].split(",").map((s) => s.trim()).filter(Boolean);

export default function Page() {
  return <Setup companies={companyNames(read("companies.yaml"))} defaultRoles={roles} />;
}
