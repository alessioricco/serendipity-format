/**
 * Read, write and validate serendipity-format content folders (docs/SPEC.md).
 *
 * Producers: writeMetadata(folder, metadata), then seal(folder) as the last step.
 * Consumers: validate(folder); upload only if errors(issues) is empty.
 */

export {
  type ChannelFile, type ChannelTarget,
  readChannelFile, resolveChannel, writeChannelFile,
} from "./channel.js";
export {
  type CheckOptions, type Ready, type ReadyFile,
  sealableFiles, seal, validate, verify, writeMetadata,
} from "./folder.js";
export {
  type ErrorCode, type Issue, type IssueCode, type Severity, type WarningCode,
  errors, formatIssue, FormatError, warnings,
} from "./issues.js";
export {
  type Chapter, type Metadata, type Producer, type Social,
  checkMetadata, chapterTime, finalDescription, FORMAT_VERSION, metadataToJson, now,
  parseMetadata, tagsLength, youtubeTxt,
} from "./metadata.js";
