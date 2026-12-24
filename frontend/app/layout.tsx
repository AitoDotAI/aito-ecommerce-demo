import "./globals.css";
import { JetBrains_Mono, Nunito, Source_Code_Pro } from "next/font/google";
import Script from "next/script";
import AppShell from "@/components/shell/AppShell";
import Analytics from "@/components/shell/Analytics";

// Same GA4 property as the other Aito demos so cohorts can be split
// across demos via the `surface` Amplitude property. Hardcoded literal
// — measurement ID is public anyway (visible in the deployed bundle
// since GA4 was launched).
const GA_MEASUREMENT_ID = "G-FDTBRCMZWJ";

// The fonts are downloaded at BUILD time and served from our own origin (next/font): a visitor's browser never contacts Google (an EU privacy
// problem for a product partners resell; and a slow network to Google held the first screen in the KPI dry run, 24.12).
// tests/no-third-party-fonts.test.mts keeps it so.
const nunito = Nunito({ subsets: ["latin", "latin-ext"], weight: ["400", "500", "600", "700", "800"], style: ["normal", "italic"],
                        display: "swap", variable: "--font-nunito" });
const jetbrainsMono = JetBrains_Mono({ subsets: ["latin", "latin-ext"], weight: ["400", "500"], display: "swap", variable: "--font-jetbrains-mono" });
const sourceCodePro = Source_Code_Pro({ subsets: ["latin", "latin-ext"], weight: ["400", "500"], display: "swap", variable: "--font-source-code-pro" });

export const metadata = {
  title: "Predictive E-commerce — by Aito",
  description:
    "Open-source reference: predictive search, recommendations, " +
    "catalog enrichment, and pattern discovery for online retail. " +
    "Powered by Aito.ai's predictive database — no model training, " +
    "no MLOps.",
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${nunito.variable} ${jetbrainsMono.variable} ${sourceCodePro.variable}`}>
      <body>
        <AppShell>{children}</AppShell>
        <Analytics />
        {/* GA4 + Amplitude carry production telemetry. Both are no-op
            on localhost — `lib/analytics.ts:isProductionHost`
            short-circuits Amplitude, and GA's `config` only emits
            after the scripts load on a real host. */}
        <Script
          src={`https://www.googletagmanager.com/gtag/js?id=${GA_MEASUREMENT_ID}`}
          strategy="afterInteractive"
        />
        <Script id="ga-init" strategy="afterInteractive">
          {`
            window.dataLayer = window.dataLayer || [];
            function gtag(){dataLayer.push(arguments);}
            gtag('js', new Date());
            gtag('config', '${GA_MEASUREMENT_ID}', {
              anonymize_ip: true,
              cookie_expires: 0,
            });
          `}
        </Script>
      </body>
    </html>
  );
}
