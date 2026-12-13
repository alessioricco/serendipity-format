#!/usr/bin/env node
/**
 * Command line: `serendipity-format validate|seal PATH...`, like Python's
 * `python -m serendipity_format`.
 *
 * Exit status: 0 when every folder is valid (warnings allowed), 1 when any has errors,
 * 2 on a usage error such as a path that is not a folder.
 */

import { readFileSync, realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { seal, validate } from "./folder.js";
import { errors, FormatError, formatIssue } from "./issues.js";

const USAGE = `usage: serendipity-format [--version] {validate,seal} ...

  validate [--no-checksums] PATH...   check content folders
  seal PATH...                        write ready.json in content folders`;

function version(): string {
  const url = new URL("../package.json", import.meta.url);
  return (JSON.parse(readFileSync(url, "utf-8")) as { version: string }).version;
}

function runValidate(paths: string[], checksums: boolean, log: (line: string) => void): number {
  let status = 0;
  for (const path of paths) {
    const issues = validate(path, { checksums });
    for (const i of issues) log(`${path}: ${formatIssue(i)}`);
    if (errors(issues).length) status = 1;
    else log(`${path}: valid`);
  }
  return status;
}

function runSeal(paths: string[], log: (line: string) => void): number {
  let status = 0;
  for (const path of paths) {
    try {
      const ready = seal(path);
      log(`${path}: sealed ${ready.files.length} files`);
    } catch (error) {
      if (!(error instanceof FormatError)) throw error;
      for (const i of error.issues) log(`${path}: ${formatIssue(i)}`);
      log(`${path}: not sealed`);
      status = 1;
    }
  }
  return status;
}

/** Run the command line with `args` (without node and the script); returns the exit status. */
export function main(args: string[], log: (line: string) => void = console.log,
                     fail: (line: string) => void = console.error): number {
  if (args[0] === "--version") {
    log(version());
    return 0;
  }
  const [command, ...rest] = args;
  const checksums = !rest.includes("--no-checksums");
  const paths = rest.filter((a) => a !== "--no-checksums");
  const unknown = paths.find((a) => a.startsWith("-"));
  if ((command !== "validate" && command !== "seal") || paths.length === 0 || unknown
      || (command === "seal" && !checksums)) {
    fail(USAGE);
    return 2;
  }
  try {
    return command === "validate" ? runValidate(paths, checksums, log) : runSeal(paths, log);
  } catch (error) {
    fail(`serendipity-format: ${(error as Error).message}`);
    return 2;
  }
}

const invoked = process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url));
if (invoked) process.exitCode = main(process.argv.slice(2));
