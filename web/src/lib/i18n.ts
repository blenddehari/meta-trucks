import en from "@/i18n/en.json";
import sq from "@/i18n/sq.json";
import mk from "@/i18n/mk.json";

export type Locale = "en" | "sq" | "mk";
export const locales: Locale[] = ["en", "sq", "mk"];
export const defaultLocale: Locale = "en";

type Messages = typeof en;
type MessageKey = keyof Messages;

const translations: Record<Locale, Messages> = { en, sq: sq as Messages, mk: mk as Messages };

export function t(locale: Locale, key: MessageKey): string {
  return translations[locale]?.[key] ?? translations.en[key] ?? key;
}

/** Replace {placeholders} in a translation string */
export function tf(
  locale: Locale,
  key: MessageKey,
  vars: Record<string, string | number>
): string {
  let str = t(locale, key);
  for (const [k, v] of Object.entries(vars)) {
    str = str.replaceAll(`{${k}}`, String(v));
  }
  return str;
}

export function isValidLocale(locale: string): locale is Locale {
  return (locales as string[]).includes(locale);
}
