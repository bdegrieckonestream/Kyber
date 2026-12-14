#!/usr/bin/env node
// Runs a repo's own GitHub Actions PR-template validator (a github-script module that
// exports async ({ github, context, core })) against a drafted PR body, offline.
// Part of the kyber team extension of the pr skill. See ../SKILL.md.
//
//   node validate_pr_body.mjs --validator <validate-pr.js> --body <body.md>
//        [--repo owner/name] [--author login] [--base <git ref>]
//
// Exit 0: the validator passed. Exit 1: it failed (reasons are printed). Exit 2: the
// validator needs something this harness does not fake (see the message).

import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import path from "node:path";

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i];
    if (!key.startsWith("--") || argv[i + 1] === undefined) {
      throw new Error(`Bad arguments near "${key}". See the header of this file.`);
    }
    args[key.slice(2)] = argv[i + 1];
  }
  return args;
}

function changedFiles(baseRef) {
  if (!baseRef) return [];
  const out = execFileSync("git", ["diff", "--numstat", `${baseRef}...HEAD`], {
    encoding: "utf8",
  });
  return out
    .split("\n")
    .filter(Boolean)
    .map((line) => {
      const [add, del, ...rest] = line.split("\t");
      const filename = rest.join("\t");
      const additions = Number(add) || 0;
      const deletions = Number(del) || 0;
      return { filename, additions, deletions, changes: additions + deletions, status: "modified" };
    });
}

const args = parseArgs(process.argv.slice(2));
if (!args.validator || !args.body) {
  console.error("Usage: validate_pr_body.mjs --validator <file> --body <file> [--repo owner/name] [--author login] [--base <ref>]");
  process.exit(2);
}

const [owner, repo] = (args.repo || "local/local").split("/");
const body = readFileSync(args.body, "utf8");
const login = args.author || "local-author";
const files = changedFiles(args.base);

// Labels, milestone and reviewers are set in the GitHub sidebar after the PR exists.
// Fake them as satisfied so the run judges the body alone; the caller lists them separately.
const pr = {
  number: 1,
  body,
  user: { login, type: "User" },
  labels: [{ name: "local-check" }],
  milestone: { title: "local-check" },
  requested_reviewers: [
    { login: "local-reviewer-1", type: "User" },
    { login: "local-reviewer-2", type: "User" },
  ],
  head: { sha: "0".repeat(40), ref: "local" },
  base: { ref: "main" },
  changed_files: files.length,
  additions: files.reduce((n, f) => n + f.additions, 0),
  deletions: files.reduce((n, f) => n + f.deletions, 0),
};

const posted = [];
const failures = [];
const infos = [];

const rest = {
  pulls: {
    get: async () => ({ data: pr }),
    listReviews: async () => ({ data: [] }),
    listFiles: async () => ({ data: files }),
  },
  issues: {
    listComments: async () => ({ data: [] }),
    createComment: async ({ body: text }) => {
      posted.push(text);
      return { data: { id: posted.length } };
    },
    updateComment: async ({ body: text }) => {
      posted.push(text);
      return { data: {} };
    },
    deleteComment: async () => ({ data: {} }),
  },
};

const unsupported = (name) => async () => {
  const error = new Error(`Validator called ${name}, which this harness does not fake.`);
  error.unsupported = 1;
  throw error;
};

const github = {
  rest: new Proxy(rest, {
    get(target, group) {
      if (group in target) {
        return new Proxy(target[group], {
          get: (inner, fn) => (fn in inner ? inner[fn] : unsupported(`github.rest.${String(group)}.${String(fn)}`)),
        });
      }
      return new Proxy({}, { get: (_, fn) => unsupported(`github.rest.${String(group)}.${String(fn)}`) });
    },
  }),
  paginate: async (fn, params) => {
    const result = await fn(params);
    return result.data;
  },
  graphql: unsupported("github.graphql"),
  request: unsupported("github.request"),
};

const context = {
  eventName: "pull_request",
  repo: { owner, repo },
  payload: { pull_request: pr, action: "ready_for_review" },
  sha: pr.head.sha,
};

const core = {
  getInput: () => "1",
  info: (m) => infos.push(String(m)),
  warning: (m) => infos.push(`warning: ${m}`),
  notice: (m) => infos.push(String(m)),
  error: (m) => failures.push(String(m)),
  setFailed: (m) => failures.push(String(m)),
  setOutput: () => {},
  summary: { addRaw: () => ({ write: async () => {} }) },
};

process.env.INPUT_PR_NUMBER = "1";

const validatorPath = path.resolve(args.validator);
const require = createRequire(import.meta.url);
let validate;
try {
  validate = require(validatorPath);
  if (typeof validate !== "function") validate = validate.default || validate.validatePr;
  await validate({ github, context, core });
} catch (error) {
  if (error.unsupported) {
    console.error(`${error.message}\nRun the real workflow instead: gh workflow run <workflow> -f pr_number=<n> (after the PR exists).`);
    process.exit(2);
  }
  console.error(`Validator crashed: ${error.stack || error}`);
  process.exit(2);
}

const verdictComment = posted.at(-1);
if (failures.length > 0) {
  console.log("PR body validation: FAILED\n");
  if (verdictComment) console.log(verdictComment);
  else console.log(failures.join("\n"));
  console.log("\nNote: labels, milestone and reviewers were faked as satisfied here. Set them in the sidebar after the PR exists.");
  process.exit(1);
}
console.log("PR body validation: PASSED");
for (const line of infos) console.log(line);
console.log("\nNote: labels, milestone and reviewers were faked as satisfied here. Set them in the sidebar after the PR exists.");
