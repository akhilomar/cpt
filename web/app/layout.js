import "./globals.css";

export const metadata = { title: "Job watcher setup", description: "Get pushed new jobs from company career pages" };

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
