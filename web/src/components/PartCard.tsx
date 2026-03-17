import Image from "next/image";
import { Part, BRAND_COLORS } from "@/lib/parts";
import { Locale, t, tf } from "@/lib/i18n";

interface PartCardProps {
  part: Part;
  locale: Locale;
}

const MailIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className="w-4 h-4">
    <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z" />
    <polyline points="22,6 12,13 2,6" />
  </svg>
);

export default function PartCard({ part, locale }: PartCardProps) {
  const badgeClass = BRAND_COLORS[part.brand] ?? "bg-zinc-600 text-white";

  const emailBody = tf(locale, "email_body", {
    ref: part.kahveci_ref,
    oem: part.oem_ref ?? "—",
    brand: part.brand,
    model: part.model ?? "—",
  });

  const emailSubject = `${t(locale, "email_subject")} — ${part.kahveci_ref}`;

  const mailtoHref = `mailto:metatraks@gmail.com?subject=${encodeURIComponent(emailSubject)}&body=${encodeURIComponent(emailBody)}`;

  return (
    <article className="group flex flex-col bg-white dark:bg-zinc-800 rounded-xl border border-zinc-200 dark:border-zinc-700 shadow-sm hover:shadow-md transition-shadow overflow-hidden">
      {/* Image */}
      <div className="relative h-40 bg-zinc-100 dark:bg-zinc-700 flex items-center justify-center overflow-hidden">
        {part.image_path ? (
          <Image
            src={`/${part.image_path}`}
            alt={part.kahveci_ref}
            fill
            className="object-contain p-2 group-hover:scale-105 transition-transform duration-300"
            sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 25vw"
          />
        ) : (
          <span className="text-xs text-zinc-400 dark:text-zinc-500">
            {t(locale, "no_image")}
          </span>
        )}
      </div>

      {/* Body */}
      <div className="flex flex-col flex-1 p-4 gap-2">
        {/* Brand + model */}
        <div className="flex items-center gap-2 flex-wrap">
          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${badgeClass}`}>
            {part.brand}
          </span>
          {part.model && (
            <span className="text-xs text-zinc-500 dark:text-zinc-400 truncate">
              {part.model}
            </span>
          )}
        </div>

        {/* KAHVECI REF */}
        <p className="text-base font-bold text-zinc-900 dark:text-white font-mono tracking-wide">
          {part.kahveci_ref}
        </p>

        {/* OEM REF */}
        {part.oem_ref && (
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            <span className="font-medium text-zinc-600 dark:text-zinc-300">
              {t(locale, "oem_ref")}:{" "}
            </span>
            <span className="font-mono">{part.oem_ref}</span>
          </p>
        )}

        {/* Suitable for + material */}
        <div className="flex flex-wrap gap-1 text-xs">
          {part.suitable_for && (
            <span className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-700 text-zinc-600 dark:text-zinc-300">
              {part.suitable_for}
            </span>
          )}
          {part.material && (
            <span className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-700 text-zinc-600 dark:text-zinc-300">
              {part.material}
            </span>
          )}
        </div>

        {/* Email button */}
        <a
          href={mailtoHref}
          className="mt-auto flex items-center justify-center gap-2 text-sm font-medium text-white bg-brand-600 hover:bg-brand-700 dark:bg-red-700 dark:hover:bg-red-800 rounded-lg px-4 py-2 transition-colors"
        >
          <MailIcon />
          {t(locale, "email_btn")}
        </a>
      </div>
    </article>
  );
}
