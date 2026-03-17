import { Locale, t } from "@/lib/i18n";

interface FooterProps {
  locale: Locale;
}

export default function Footer({ locale }: FooterProps) {
  return (
    <footer className="mt-16 border-t border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-900">
      <div className="max-w-7xl mx-auto px-4 py-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
        {/* Brand */}
        <div>
          <h3 className="font-bold text-zinc-900 dark:text-white text-lg mb-2">Meta Truck</h3>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            {t(locale, "site_description")}
          </p>
        </div>

        {/* Contact */}
        <div>
          <h3 className="font-semibold text-zinc-900 dark:text-white mb-2">
            {t(locale, "contact_us")}
          </h3>
          <ul className="space-y-1 text-sm text-zinc-600 dark:text-zinc-400">
            <li>
              <span className="font-medium">{t(locale, "email_label")}: </span>
              <a
                href="mailto:metatraks@gmail.com"
                className="text-brand-600 dark:text-red-400 hover:underline"
              >
                metatraks@gmail.com
              </a>
            </li>
            <li>
              <span className="font-medium">{t(locale, "phone_label")}: </span>
              <span className="text-zinc-500">—</span>
            </li>
          </ul>
        </div>

        {/* Legal */}
        <div>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-2">
            {t(locale, "footer_note")}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            © {new Date().getFullYear()} Meta Truck
          </p>
        </div>
      </div>
    </footer>
  );
}
