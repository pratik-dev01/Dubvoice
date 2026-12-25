import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DubVoice — English to Hindi Video Dubbing",
  description:
    "Upload an English video, track AI-powered Hindi dubbing progress, and download the dubbed MP4.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
