/**
 * Validation issues and their codes.
 *
 * The codes are part of the format: the Python and Node libraries report the same code for
 * the same failure (see docs/HANDOVER.md and examples/).
 */

/** Codes of errors: the folder must not be uploaded. */
export type ErrorCode =
  | "not_ready"
  | "unsupported_format_version"
  | "invalid_json"
  | "metadata_schema"
  | "ready_schema"
  | "tags_too_long"
  | "description_too_long"
  | "invalid_chapters"
  | "invalid_folder_name"
  | "thumbnail_count"
  | "missing_file"
  | "unexpected_file"
  | "unlisted_file"
  | "checksum_mismatch"
  // Not about a content folder: a channel.md in a folder above it (SPEC section 7).
  | "invalid_channel_file";

/** Codes of warnings: the folder stays valid. */
export type WarningCode = "youtube_txt_mismatch";

export type IssueCode = ErrorCode | WarningCode;
export type Severity = "error" | "warning";

/**
 * One problem found in a folder. `path` is the file it is about, relative to the folder
 * with `/` separators, or null when it is about the folder as a whole.
 */
export interface Issue {
  code: IssueCode;
  message: string;
  path: string | null;
  severity: Severity;
}

export function issue(code: IssueCode, message: string, path: string | null = null,
                      severity: Severity = "error"): Issue {
  return { code, message, path, severity };
}

/** `error metadata_schema: metadata.json: /title: ...`, the same text as Python's str(). */
export function formatIssue(i: Issue): string {
  const where = i.path ? `${i.path}: ` : "";
  return `${i.severity} ${i.code}: ${where}${i.message}`;
}

/** The issues that make a folder invalid. */
export function errors(issues: readonly Issue[]): Issue[] {
  return issues.filter((i) => i.severity === "error");
}

/** The issues that leave a folder valid. */
export function warnings(issues: readonly Issue[]): Issue[] {
  return issues.filter((i) => i.severity === "warning");
}

/** Thrown when data or a folder breaks the format; `issues` says how. */
export class FormatError extends Error {
  readonly issues: Issue[];

  constructor(issues: Issue[]) {
    super(issues.map(formatIssue).join("; ") || "invalid");
    this.name = "FormatError";
    this.issues = issues;
  }
}
