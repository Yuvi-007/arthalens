// Non-blocking security hooks (finding A2). They never block (always exit 0): the hard stops are
// the deny rules in .claude/settings.json.
//   PreToolUse: reads the tool call from stdin and warns when it touches secrets, runs a
//               history-destroying git command or dumps the environment.
//   --stop:     Stop hook; warns if uncommitted changes add a credential-like string or a .env
//               file is staged.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

const CREDENTIAL = /\b(AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|sk-[A-Za-z0-9]{20,})/;
const RULES = [
  [/(^|[\\/\s"'=])\.env(?!\.example)(\.[\w-]+)?\b/i, "touches a .env file (secrets): never print or commit its values"],
  [/\.(pem|key|p12|pfx)\b|id_(rsa|ed25519)\b/i, "touches a private key file"],
  [CREDENTIAL, "contains what looks like a live credential"],
  [/git\s+push\s+.*(--force\b|-f\b)|git\s+reset\s+--hard|git\s+clean\s+-[a-z]*f/i, "rewrites or discards git history/work"],
  [/\b(curl|wget|Invoke-WebRequest)\b[^|]*\|\s*(ba)?sh\b/i, "pipes a download straight into a shell"],
  [/(^|[;&|]\s*)(printenv|env)\s*($|\|)|\$env:|Get-ChildItem\s+env:/im, "dumps environment variables (may include secrets)"],
];

const warn = (reasons) => {
  if (reasons.length) {
    process.stdout.write(JSON.stringify({ systemMessage: `RetailEdge security hook: ${reasons.join("; ")}.` }));
  }
  process.exit(0);
};

if (process.argv.includes("--stop")) {
  const git = (...args) => {
    try {
      return execFileSync("git", args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
    } catch {
      return "";
    }
  };
  const added = git("diff", "HEAD", "--unified=0").split("\n").filter((l) => l.startsWith("+"));
  const staged = git("diff", "--cached", "--name-only").split("\n");
  const reasons = [];
  if (added.some((l) => CREDENTIAL.test(l))) reasons.push("uncommitted changes add a credential-like string");
  if (staged.some((f) => /(^|\/)\.env(\.(?!example$)[\w-]+)?$/.test(f))) reasons.push("a .env file is staged");
  warn(reasons);
}

let input = {};
try {
  input = JSON.parse(readFileSync(0, "utf8") || "{}");
} catch {
  process.exit(0); // unreadable input: stay out of the way
}
const t = input.tool_input ?? {};
const text = [t.command, t.file_path, t.path, t.pattern, t.content?.slice?.(0, 4000)]
  .filter((v) => typeof v === "string")
  .join("\n");
const hits = RULES.filter(([re]) => re.test(text)).map(([, why]) => why);
warn(hits.length ? [`${input.tool_name ?? "tool"} call ${hits.join("; ")}`] : []);
