// Server-only: uses Node.js fs to load parts from JSON
import fs from "fs";
import path from "path";
import type { Part } from "./parts";

export function loadParts(): Part[] {
  const filePath = path.join(process.cwd(), "..", "data", "parts.json");
  const raw = fs.readFileSync(filePath, "utf-8");
  return JSON.parse(raw) as Part[];
}
