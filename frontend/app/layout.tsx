import type { Metadata } from "next";
import { Geist, Geist_Mono, Archivo, Archivo_Black } from "next/font/google";
import "./globals.css";
import ProfileGate from "@/components/ProfileGate";
import NavBar from "@/components/NavBar";
import { AuthPromptProvider } from "@/components/AuthPrompt";
import LoadingScreen from "@/components/LoadingScreen";
import SiteFooter from "@/components/SiteFooter";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

const archivoBlack = Archivo_Black({
  variable: "--font-archivo-black",
  subsets: ["latin"],
  weight: "400",
});

// The lighter companion to Archivo Black, for details set beside a title.
const archivo = Archivo({
  variable: "--font-archivo",
  subsets: ["latin"],
  axes: ["wdth"],
});

const TITLE = "Cinner: movie picks that learn your taste";
const DESCRIPTION =
  "Rate the movies you've seen, keep a watchlist, and get recommendations built around your own taste.";

export const metadata: Metadata = {
  // Link previews need absolute URLs; the image itself is app/opengraph-image.png.
  metadataBase: new URL("https://cinner.vercel.app"),
  // Every page names its own tab; pages that are client components do it in a
  // layout.tsx next to them, because metadata only works in server components.
  title: { default: TITLE, template: "Cinner: %s" },
  description: DESCRIPTION,
  openGraph: { type: "website", siteName: "Cinner", title: TITLE, description: DESCRIPTION },
  twitter: { card: "summary_large_image", title: TITLE, description: DESCRIPTION },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} ${archivo.variable} ${archivoBlack.variable} h-full antialiased`}
    >
      <head>
        {/* Opens the connection to TMDB's poster CDN before the first
            <img> tag is even created, so the homepage's floating posters
            aren't each paying DNS+TCP+TLS setup time on top of the fetch. */}
        <link rel="preconnect" href="https://image.tmdb.org" crossOrigin="anonymous" />
        <link rel="dns-prefetch" href="https://image.tmdb.org" />
      </head>
      <body className="min-h-full flex flex-col">
        <AuthPromptProvider>
          <NavBar />
          <div className="flex flex-1 flex-col">
            <LoadingScreen>
              <ProfileGate />
              {children}
            </LoadingScreen>
          </div>
          <SiteFooter />
        </AuthPromptProvider>
      </body>
    </html>
  );
}
