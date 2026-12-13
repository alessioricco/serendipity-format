/**
 * A small JSON Schema (Draft 2020-12) checker for the format's own schemas.
 *
 * The schemas are read from `schema/` at the package root, the source of truth. Only the
 * keywords those schemas use are supported; any other keyword throws when the schema is
 * loaded, so a schema change cannot be silently ignored. Mirrors python/.../schema.py.
 */

import { readFileSync } from "node:fs";

import { codePoints, isObject } from "./json.js";

type Node = Record<string, unknown> | boolean;

const ANNOTATIONS = ["$schema", "$id", "title", "description", "$defs"];
const KEYWORDS = new Set([
  ...ANNOTATIONS,
  "$ref", "type", "const", "enum",
  "minLength", "maxLength", "pattern",
  "minimum", "exclusiveMinimum",
  "minItems", "items",
  "required", "properties", "patternProperties", "additionalProperties",
]);

const regexes = new Map<string, RegExp>();

function regex(pattern: string): RegExp {
  let re = regexes.get(pattern);
  if (!re) {
    // The `u` flag: code points, and ECMA-262 semantics as JSON Schema specifies.
    re = new RegExp(pattern, "u");
    regexes.set(pattern, re);
  }
  return re;
}

function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isType(value: unknown, kind: string): boolean {
  switch (kind) {
    case "object": return isObject(value);
    case "array": return Array.isArray(value);
    case "string": return typeof value === "string";
    case "boolean": return typeof value === "boolean";
    case "null": return value === null;
    case "number": return isNumber(value);
    case "integer": return isNumber(value) && Number.isInteger(value);
    default: throw new Error(`unsupported type '${kind}'`);
  }
}

/** Equality as JSON Schema defines it: `true` is not `1`, `1.0` is `1`. */
export function jsonEqual(a: unknown, b: unknown): boolean {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((x, i) => jsonEqual(x, b[i]));
  }
  if (isObject(a) && isObject(b)) {
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length
      && keys.every((k) => Object.hasOwn(b, k) && jsonEqual(a[k], b[k]));
  }
  return a === b;
}

function pointer(path: string, key: string | number): string {
  return `${path}/${String(key).replaceAll("~", "~0").replaceAll("/", "~1")}`;
}

function quote(value: unknown): string {
  // Python's json.dumps of a schema constant, for identical messages.
  return JSON.stringify(value).replaceAll(",", ", ").replaceAll(":", ": ");
}

/** A loaded schema. `errors(value)` returns one message per failed rule. */
export class Schema {
  readonly document: Record<string, unknown>;

  constructor(document: Record<string, unknown>) {
    this.document = document;
    this.checkKeywords(document);
  }

  private checkKeywords(node: unknown): void {
    if (typeof node === "boolean") return;
    if (!isObject(node)) throw new Error("a schema must be an object or a boolean");
    const unknown = Object.keys(node).filter((k) => !KEYWORDS.has(k)).sort();
    if (unknown.length) throw new Error(`unsupported schema keywords: ${unknown.join(", ")}`);
    for (const key of ["properties", "patternProperties", "$defs"]) {
      const group = node[key];
      if (isObject(group)) Object.values(group).forEach((sub) => this.checkKeywords(sub));
    }
    for (const key of ["items", "additionalProperties"]) {
      if (key in node) this.checkKeywords(node[key]);
    }
  }

  private resolve(ref: string): Node {
    if (!ref.startsWith("#/")) throw new Error(`unsupported $ref '${ref}'`);
    let node: unknown = this.document;
    for (const part of ref.slice(2).split("/")) {
      node = (node as Record<string, unknown>)[part.replaceAll("~1", "/").replaceAll("~0", "~")];
    }
    return node as Node;
  }

  errors(value: unknown): string[] {
    const out: string[] = [];
    this.validate(this.document, value, "", out);
    return out;
  }

  private validate(schema: Node, value: unknown, path: string, out: string[]): void {
    const where = path || "/";
    if (schema === true) return;
    if (schema === false) {
      out.push(`${where}: not allowed`);
      return;
    }
    if (typeof schema.$ref === "string") this.validate(this.resolve(schema.$ref), value, path, out);
    const kind = schema.type;
    if (typeof kind === "string" && !isType(value, kind)) {
      out.push(`${where}: must be of type ${kind}`);
      return;
    }
    if ("const" in schema && !jsonEqual(value, schema.const)) {
      out.push(`${where}: must be ${quote(schema.const)}`);
    }
    if (Array.isArray(schema.enum) && !schema.enum.some((e) => jsonEqual(value, e))) {
      out.push(`${where}: must be one of ${schema.enum.map(quote).join(", ")}`);
    }

    if (typeof value === "string") {
      const length = codePoints(value);
      if (typeof schema.minLength === "number" && length < schema.minLength) {
        out.push(`${where}: shorter than ${schema.minLength} characters`);
      }
      if (typeof schema.maxLength === "number" && length > schema.maxLength) {
        out.push(`${where}: longer than ${schema.maxLength} characters`);
      }
      if (typeof schema.pattern === "string" && !regex(schema.pattern).test(value)) {
        out.push(`${where}: does not match ${schema.pattern}`);
      }
    }

    if (isNumber(value)) {
      if (typeof schema.minimum === "number" && value < schema.minimum) {
        out.push(`${where}: must be at least ${schema.minimum}`);
      }
      if (typeof schema.exclusiveMinimum === "number" && value <= schema.exclusiveMinimum) {
        out.push(`${where}: must be greater than ${schema.exclusiveMinimum}`);
      }
    }

    if (Array.isArray(value)) {
      if (typeof schema.minItems === "number" && value.length < schema.minItems) {
        out.push(`${where}: must have at least ${schema.minItems} items`);
      }
      if ("items" in schema) {
        value.forEach((item, index) => this.validate(schema.items as Node, item, pointer(path, index), out));
      }
    }

    if (isObject(value)) {
      for (const key of (schema.required as string[] | undefined) ?? []) {
        if (!Object.hasOwn(value, key)) out.push(`${where}: missing required key '${key}'`);
      }
      const properties = (schema.properties ?? {}) as Record<string, Node>;
      const patterns = (schema.patternProperties ?? {}) as Record<string, Node>;
      for (const [key, item] of Object.entries(value)) {
        let matched = false;
        if (Object.hasOwn(properties, key)) {
          matched = true;
          this.validate(properties[key]!, item, pointer(path, key), out);
        }
        for (const [pattern, sub] of Object.entries(patterns)) {
          if (regex(pattern).test(key)) {
            matched = true;
            this.validate(sub, item, pointer(path, key), out);
          }
        }
        if (!matched && "additionalProperties" in schema) {
          const extra = schema.additionalProperties as Node;
          if (extra === false) out.push(`${where}: unknown key '${key}'`);
          else this.validate(extra, item, pointer(path, key), out);
        }
      }
    }
  }
}

const loaded = new Map<string, Schema>();

/** Load a schema from the package's `schema/` folder: "metadata" or "ready". */
export function load(name: "metadata" | "ready"): Schema {
  let schema = loaded.get(name);
  if (!schema) {
    const url = new URL(`../schema/${name}.schema.json`, import.meta.url);
    schema = new Schema(JSON.parse(readFileSync(url, "utf-8")) as Record<string, unknown>);
    loaded.set(name, schema);
  }
  return schema;
}
