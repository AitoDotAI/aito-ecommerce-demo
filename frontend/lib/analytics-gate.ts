/**
 * When usage analytics may run (Antti 24.12, item 89): only on a production host, never for a bot, and only after the visitor has said yes in
 * the consent prompt (components/shell/ConsentPrompt.tsx). Until then nothing is loaded: the GA4 script is added to the page by loadGtag, called
 * from lib/analytics.ts only when analyticsAllowed() is true, and Amplitude is not initialised. No React and no imports, so
 * tests/analytics-consent.test.mts tests it in node.
 */

export const CONSENT_KEY = "ecom.analyticsConsent";
export const GA_SCRIPT_HOST = "www.googletagmanager.com";
const GA_SCRIPT_ID = "ga4-gtag";

export type Choice = "granted" | "denied";
type Storage = { getItem(key: string): string | null; setItem(key: string, value: string): void };
export type Visitor = { host: string; userAgent: string; storage: Storage | null };

/** A local or test host is never production: a laptop, a rehearsal, a dry run or a CI browser must not count as a visitor. */
export function isProductionHost(host: string): boolean {
  const h = host.toLowerCase().replace(/^\[|\]$/g, "");
  if (!h || h === "localhost" || h === "::1" || h === "0.0.0.0" || /^127\./.test(h)) return false;
  return ![".local", ".localhost", ".test", ".invalid", ".example"].some((suffix) => h.endsWith(suffix));
}

export function isBot(userAgent: string): boolean {
  return /bot|crawler|spider|crawling|preview|headless/i.test(userAgent);
}

/** The visitor's stored choice; blocked storage or an unknown value is no choice (so no analytics). */
export function consentChoice(storage: Storage | null): Choice | null {
  try {
    const v = storage?.getItem(CONSENT_KEY) ?? null;
    return v === "granted" || v === "denied" ? v : null;
  } catch (e) {
    console.warn("[analytics] consent storage unreadable; treating as no choice:", e);
    return null;
  }
}

/** Stores the choice; false when storage refused it (the choice then holds for this page only). */
export function rememberChoice(storage: Storage | null, choice: Choice): boolean {
  try {
    if (!storage) return false;
    storage.setItem(CONSENT_KEY, choice);
    return true;
  } catch (e) {
    console.warn("[analytics] consent choice not stored (storage blocked); it holds for this page only:", e);
    return false;
  }
}

export function analyticsAllowed(v: Visitor): boolean {
  return isProductionHost(v.host) && !isBot(v.userAgent) && consentChoice(v.storage) === "granted";
}

export function showConsentPrompt(v: Visitor): boolean {
  return isProductionHost(v.host) && !isBot(v.userAgent) && consentChoice(v.storage) === null;
}

type Doc = {
  createElement(tag: string): { src: string; async: boolean; id: string };
  getElementById(id: string): unknown;
  head: { appendChild(el: { src: string; async: boolean; id: string }): unknown };
};
type Win = { dataLayer?: unknown[]; gtag?: (...args: unknown[]) => void };

/** Adds the GA4 script and queues its config. Idempotent. Call only after analyticsAllowed(). */
export function loadGtag(doc: Doc, win: Win, measurementId: string): void {
  if (doc.getElementById(GA_SCRIPT_ID)) return;
  win.dataLayer = win.dataLayer || [];
  // gtag must push the arguments object itself, not an array: GA4 reads it that way
  win.gtag = function gtag() { (win.dataLayer as unknown[]).push(arguments); };   // eslint-disable-line prefer-rest-params
  win.gtag("js", new Date());
  win.gtag("config", measurementId, { anonymize_ip: true, cookie_expires: 0 });
  const script = doc.createElement("script");
  script.id = GA_SCRIPT_ID;
  script.async = true;
  script.src = `https://${GA_SCRIPT_HOST}/gtag/js?id=${encodeURIComponent(measurementId)}`;
  doc.head.appendChild(script);
}
