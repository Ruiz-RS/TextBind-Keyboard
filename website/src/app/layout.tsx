import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TextBind Keyboard — Automatización instantánea por tecla",
  description:
    "Asigna cualquier texto a una tecla o combinación global en Windows. Ligero, instantáneo, en bandeja del sistema e inicio automático.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es">
      <body className="min-h-screen bg-[#030014] text-slate-100 antialiased selection:bg-purple-500/30 selection:text-purple-100">
        {children}
      </body>
    </html>
  );
}
