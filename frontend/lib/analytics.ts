/**
 * Amplitude + GA4 analytics for the Predictive E-commerce demo.
 *
 * SURFACE identifies which Aito surface emitted the event so the
 * shared Amplitude workspace can slice cross-surface funnels
 * (landing → demo → console).
 *
 * The Amplitude key is provisioned at build time via aito-demo-server's
 * `env_secrets` (sourced from Azure Key Vault) and reaches this bundle as
 * a `NEXT_PUBLIC_*` env var baked in by `next build`; never commit it.
 * The GA4 measurement ID below is public.
 *
 * Nothing runs until the visitor has said yes on a production host
 * (`lib/analytics-gate.ts`, Antti 24.12): no GA4 script, no Amplitude,
 * no events.
 */

import * as amplitude from "@amplitude/analytics-browser";

import { type Choice, analyticsAllowed, loadGtag, rememberChoice, showConsentPrompt } from "@/lib/analytics-gate";

const SURFACE = "ecommerce-demo";

/** Phone or desktop by the width at the first event, kept for the session so turning a phone does not change it. A hint for comparing phone visitors
 *  before and after the first-visit tour; Amplitude's own device type from the user agent is the better cut. */
let sessionDevice: "mobile" | "desktop" | undefined;
const device = () => (sessionDevice ??= window.innerWidth <= 900 ? "mobile" : "desktop");

type Props = Record<string, unknown>;
type Traits = Record<string, unknown>;

declare global {
  interface Window {
    gtag?: (...args: unknown[]) => void;
  }
}

let initialized = false;
/** The choice made on this page when storage refused to keep it (rememberChoice returned false). */
let pageChoice: Choice | null = null;

// Same GA4 property as the other Aito demos so cohorts can be split across demos via the `surface` property. The measurement ID is public
// (it is in any page that loads GA4).
const GA_MEASUREMENT_ID = "G-FDTBRCMZWJ";

function visitor() {
  let storage: Storage | null = null;
  try { storage = window.localStorage; } catch (e) { console.warn("[analytics] localStorage unavailable:", e); }
  const stored = pageChoice ? { getItem: () => pageChoice, setItem: () => {} } : storage;
  return { host: window.location.hostname, userAgent: navigator.userAgent, storage: stored };
}

/** Whether the consent prompt should show: a production host and no choice made yet. */
export function needsConsent(): boolean {
  if (typeof window === "undefined") return false;
  return showConsentPrompt(visitor());
}

/** The visitor's answer in the consent prompt. A yes starts analytics at once (and counts the page they are on). */
export function chooseAnalytics(choice: Choice): void {
  if (typeof window === "undefined") return;
  let storage: Storage | null = null;
  try { storage = window.localStorage; } catch (e) { console.warn("[analytics] localStorage unavailable:", e); }
  if (!rememberChoice(storage, choice)) pageChoice = choice;
  if (choice === "granted") {
    initAnalytics();
    trackPage(window.location.pathname);
  }
}

function gtagSafe(...args: unknown[]): void {
  if (initialized && typeof window !== "undefined" && window.gtag) {
    window.gtag(...args);
  }
}

/** Initialize GA4 and Amplitude, only on a production host, for a non-bot, after the visitor said yes (lib/analytics-gate.ts). Idempotent:
 *  safe to call from multiple components or React strict-mode double effects. Until it has run, nothing is loaded or sent. */
export function initAnalytics(): void {
  if (initialized) return;
  if (typeof window === "undefined") return;
  if (!analyticsAllowed(visitor())) return;

  loadGtag(document as unknown as Parameters<typeof loadGtag>[0], window, GA_MEASUREMENT_ID);   // the DOM types are wider than the gate's minimal ones
  initialized = true;

  const amplitudeKey = process.env.NEXT_PUBLIC_AMPLITUDE_KEY;
  if (!amplitudeKey) {
    console.warn("[analytics] NEXT_PUBLIC_AMPLITUDE_KEY not set; Amplitude disabled.");
    return;
  }
  amplitudeOn = true;
  amplitude.init(amplitudeKey, {
    serverZone: "EU",
    cookieOptions: { domain: ".aito.ai" },
    defaultTracking: {
      // Disabled — `trackPage()` is the source of truth for page views
      // (App Router soft navigations don't fire history events reliably,
      // and defaultTracking would produce a second event under a
      // different name `[Amplitude] Page Viewed`).
      pageViews: false,
      sessions: true,
      formInteractions: false,
      fileDownloads: false,
    },
  });
}

let amplitudeOn = false;

export function trackPage(pageName: string, properties: Props = {}): void {
  if (!initialized) return;
  const withSurface = { ...properties, surface: SURFACE, device: device() };
  if (amplitudeOn) amplitude.track(`Page View: ${pageName}`, withSurface);
  gtagSafe("event", "page_view", { page_title: pageName, ...withSurface });
}

export function trackEvent(event: string, properties: Props = {}): void {
  if (!initialized) return;
  const withSurface = { ...properties, surface: SURFACE, device: device() };
  if (amplitudeOn) amplitude.track(event, withSurface);
  gtagSafe("event", event, withSurface);
}

export function identifyUser(userId: string, traits: Traits = {}): void {
  if (!userId) return;
  if (!initialized) return;
  if (amplitudeOn) {
    amplitude.setUserId(userId);
    const id = new amplitude.Identify();
    Object.entries(traits).forEach(([k, v]) => id.set(k, v as never));
    amplitude.identify(id);
  }
  gtagSafe("set", { user_id: userId, ...traits });
}
