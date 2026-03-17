"use client";

import { Locale, tf } from "@/lib/i18n";

interface PaginationProps {
  page: number;
  totalPages: number;
  locale: Locale;
  onPage: (p: number) => void;
}

export default function Pagination({ page, totalPages, locale, onPage }: PaginationProps) {
  if (totalPages <= 1) return null;

  // Build page window: always show first, last, and ±2 around current
  const pages = new Set<number>();
  pages.add(1);
  pages.add(totalPages);
  for (let i = Math.max(1, page - 2); i <= Math.min(totalPages, page + 2); i++) {
    pages.add(i);
  }
  const sorted = Array.from(pages).sort((a, b) => a - b);

  const btn =
    "w-9 h-9 flex items-center justify-center rounded-lg text-sm font-medium transition-colors";
  const active = "bg-brand-600 text-white dark:bg-red-700";
  const inactive =
    "text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800";
  const disabled = "opacity-40 cursor-not-allowed";

  return (
    <nav
      aria-label="Pagination"
      className="flex items-center justify-center gap-1 mt-8 flex-wrap"
    >
      <button
        onClick={() => onPage(page - 1)}
        disabled={page === 1}
        className={`${btn} ${page === 1 ? disabled : inactive} px-3`}
      >
        ‹
      </button>

      {sorted.map((p, i) => {
        const prev = sorted[i - 1];
        return (
          <span key={p} className="flex items-center gap-1">
            {prev && p - prev > 1 && (
              <span className="w-9 h-9 flex items-center justify-center text-zinc-400">…</span>
            )}
            <button
              onClick={() => onPage(p)}
              className={`${btn} ${p === page ? active : inactive}`}
              aria-current={p === page ? "page" : undefined}
            >
              {p}
            </button>
          </span>
        );
      })}

      <button
        onClick={() => onPage(page + 1)}
        disabled={page === totalPages}
        className={`${btn} ${page === totalPages ? disabled : inactive} px-3`}
      >
        ›
      </button>
    </nav>
  );
}
