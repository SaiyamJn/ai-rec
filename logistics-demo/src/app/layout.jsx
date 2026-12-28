import { Bricolage_Grotesque, Red_Hat_Display, Space_Grotesk } from "next/font/google";
import Shell from "@/components/Shell";
import "./globals.css";

const bricolage = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font-bricolage" });
const spaceGrotesk = Space_Grotesk({ subsets: ["latin"], variable: "--font-space" });
const redHat = Red_Hat_Display({ subsets: ["latin"], variable: "--font-redhat" });

export const metadata = {
  title: "Cargo Desk",
  description: "A logistics and supply chain platform whose recommendations come from AiREC, by themselves.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${bricolage.variable} ${spaceGrotesk.variable} ${redHat.variable}`}>
      <body className="min-h-screen bg-gradient-to-br from-rose-50/60 via-white to-cyan-50/60 bg-fixed text-neutral-900">
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
