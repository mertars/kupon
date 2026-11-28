import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kupon",
  description: "Süper Lig ve Şampiyonlar Ligi için model olasılıkları",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="tr">
      <body>{children}</body>
    </html>
  );
}
