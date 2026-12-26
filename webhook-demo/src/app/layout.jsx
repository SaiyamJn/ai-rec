import { Bricolage_Grotesque, Red_Hat_Display, Space_Grotesk } from "next/font/google";
import "./globals.css";

const bricolage = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font-bricolage" });
const spaceGrotesk = Space_Grotesk({ subsets: ["latin"], variable: "--font-space" });
const redHat = Red_Hat_Display({ subsets: ["latin"], variable: "--font-redhat" });

export const metadata = {
  title: "Customer app for AiREC",
  description:
    "Plays the part of a customer: connects with its API key, asks AiREC for recommendations and receives its webhooks.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${bricolage.variable} ${spaceGrotesk.variable} ${redHat.variable}`}>
      <body className="min-h-screen bg-gradient-to-br from-rose-50/60 via-white to-cyan-50/60 text-neutral-900">
        {children}
      </body>
    </html>
  );
}
