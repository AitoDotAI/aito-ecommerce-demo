import "./globals.css";
import { JetBrains_Mono, Nunito, Source_Code_Pro } from "next/font/google";
import AppShell from "@/components/shell/AppShell";
import Analytics from "@/components/shell/Analytics";
import ConsentPrompt from "@/components/shell/ConsentPrompt";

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
        {/* GA4 and Amplitude load only on a production host after the visitor's yes (lib/analytics-gate.ts); the layout itself loads no
            analytics script. tests/analytics-consent.test.mts keeps it so. */}
        <ConsentPrompt />
      </body>
    </html>
  );
}
