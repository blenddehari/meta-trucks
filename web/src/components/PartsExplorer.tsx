"use client";

import { useState, useMemo, useCallback } from "react";
import {
  Part,
  BRANDS,
  filterParts,
  getModels,
  paginateParts,
  PAGE_SIZE,
  type FilterState,
} from "@/lib/parts";
import { Locale, t, tf } from "@/lib/i18n";
import PartCard from "./PartCard";
import Pagination from "./Pagination";

interface PartsExplorerProps {
  parts: Part[];
  locale: Locale;
}

const SearchIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className="w-4 h-4 text-zinc-400">
    <circle cx="11" cy="11" r="8" />
    <line x1="21" y1="21" x2="16.65" y2="16.65" />
  </svg>
);

export default function PartsExplorer({ parts, locale }: PartsExplorerProps) {
  const [filter, setFilter] = useState<FilterState>({ brand: "", model: "", search: "" });
  const [page, setPage] = useState(1);

  const resetPage = useCallback(() => setPage(1), []);

  const setBrand = (brand: string) => {
    setFilter({ brand, model: "", search: filter.search });
    resetPage();
  };

  const setModel = (model: string) => {
    setFilter({ ...filter, model });
    resetPage();
  };

  const setSearch = (search: string) => {
    setFilter({ ...filter, search });
    resetPage();
  };

  const models = useMemo(() => getModels(parts, filter.brand), [parts, filter.brand]);
  const filtered = useMemo(() => filterParts(parts, filter), [parts, filter]);
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const pageParts = useMemo(() => paginateParts(filtered, page), [filtered, page]);

  const selectClass =
    "w-full rounded-lg border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-600 dark:focus:ring-red-700";

  return (
    <>
      {/* Search + filters bar */}
      <div className="bg-white dark:bg-zinc-800 rounded-xl border border-zinc-200 dark:border-zinc-700 p-4 mb-6 shadow-sm">
        <div className="flex flex-col sm:flex-row gap-3">
          {/* Search */}
          <div className="relative flex-1">
            <span className="absolute left-3 top-1/2 -translate-y-1/2">
              <SearchIcon />
            </span>
            <input
              type="search"
              value={filter.search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t(locale, "search_placeholder")}
              className="w-full pl-9 pr-4 py-2 rounded-lg border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 text-sm focus:outline-none focus:ring-2 focus:ring-brand-600 dark:focus:ring-red-700"
            />
          </div>

          {/* Brand filter */}
          <div className="sm:w-44">
            <select
              value={filter.brand}
              onChange={(e) => setBrand(e.target.value)}
              aria-label={t(locale, "brand_label")}
              className={selectClass}
            >
              <option value="">{t(locale, "all_brands")}</option>
              {BRANDS.map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </div>

          {/* Model filter */}
          <div className="sm:w-52">
            <select
              value={filter.model}
              onChange={(e) => setModel(e.target.value)}
              aria-label={t(locale, "model_label")}
              className={selectClass}
              disabled={models.length === 0}
            >
              <option value="">{t(locale, "all_models")}</option>
              {models.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Results count */}
      <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">
        {tf(locale, "results_count", { count: filtered.length })}
      </p>

      {/* Grid */}
      {pageParts.length === 0 ? (
        <div className="text-center py-20 text-zinc-400 dark:text-zinc-500">
          {t(locale, "no_results")}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {pageParts.map((part) => (
            <PartCard key={part.id} part={part} locale={locale} />
          ))}
        </div>
      )}

      {/* Pagination */}
      <Pagination
        page={page}
        totalPages={totalPages}
        locale={locale}
        onPage={(p) => {
          setPage(p);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }}
      />

      {/* Page info */}
      {totalPages > 1 && (
        <p className="text-center text-xs text-zinc-400 dark:text-zinc-500 mt-3">
          {tf(locale, "page_of", { current: page, total: totalPages })}
        </p>
      )}
    </>
  );
}
