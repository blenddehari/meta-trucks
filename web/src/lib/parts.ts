// Client-safe types and utilities — no Node.js imports

export type Brand = "VOLVO" | "MERCEDES" | "MAN" | "SCANIA";

export interface Part {
  id: number;
  brand: Brand;
  model: string | null;
  kahveci_ref: string;
  oem_ref: string | null;
  suitable_for: string | null;
  material: string | null;
  section: string | null;
  page_number: number;
  image_path: string | null;
}

export interface FilterState {
  brand: string;
  model: string;
  search: string;
}

export const BRANDS: Brand[] = ["VOLVO", "MERCEDES", "MAN", "SCANIA"];

export const BRAND_COLORS: Record<Brand, string> = {
  VOLVO:    "bg-blue-700 text-white",
  MERCEDES: "bg-zinc-800 text-white",
  MAN:      "bg-red-700 text-white",
  SCANIA:   "bg-amber-600 text-white",
};

export function getModels(parts: Part[], brand: string): string[] {
  const models = new Set<string>();
  for (const p of parts) {
    if ((!brand || p.brand === brand) && p.model) {
      models.add(p.model);
    }
  }
  return Array.from(models).sort();
}

export function filterParts(parts: Part[], filter: FilterState): Part[] {
  const search = filter.search.trim().toLowerCase();
  return parts.filter((p) => {
    if (filter.brand && p.brand !== filter.brand) return false;
    if (filter.model && p.model !== filter.model) return false;
    if (search) {
      const haystack = [p.kahveci_ref, p.oem_ref, p.model, p.suitable_for, p.brand]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(search)) return false;
    }
    return true;
  });
}

export const PAGE_SIZE = 20;

export function paginateParts(parts: Part[], page: number): Part[] {
  const start = (page - 1) * PAGE_SIZE;
  return parts.slice(start, start + PAGE_SIZE);
}
