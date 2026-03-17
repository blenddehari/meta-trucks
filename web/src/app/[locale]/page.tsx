import { loadParts } from "@/lib/parts-server";
import { Locale, isValidLocale, defaultLocale, t } from "@/lib/i18n";
import { locales } from "@/lib/i18n";
import PartsExplorer from "@/components/PartsExplorer";

interface PageProps {
  params: { locale: string };
}

export function generateStaticParams() {
  return locales.map((locale) => ({ locale }));
}

export default function LocalePage({ params }: PageProps) {
  const locale: Locale = isValidLocale(params.locale) ? params.locale : defaultLocale;
  const parts = loadParts();

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Hero */}
      <section className="mb-8 text-center">
        <h1 className="text-3xl sm:text-4xl font-extrabold text-zinc-900 dark:text-white mb-3">
          {t(locale, "hero_heading")}
        </h1>
        <p className="text-zinc-500 dark:text-zinc-400 max-w-xl mx-auto text-sm sm:text-base">
          {t(locale, "hero_subheading")}
        </p>
      </section>

      <PartsExplorer parts={parts} locale={locale} />
    </div>
  );
}
